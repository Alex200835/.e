import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import psycopg2

# Параметры подключения к БД
DB_CONFIG = {
    "dbname": "laws_db",
    "user": "postgres",
    "password": "postgres",
    "host": "localhost",
    "port": "5432"
}

def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)

def insert_plan(conn, plan_data):
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO plans (number, title, status, source_url)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (number) DO UPDATE SET
                title = EXCLUDED.title,
                status = EXCLUDED.status
            RETURNING id;
        """, (plan_data['number'], plan_data['title'], plan_data['status'], plan_data['source_url']))
        plan_id = cur.fetchone()[0]
        conn.commit()
        return plan_id

def insert_stage(conn, plan_id, stage_type_id, instance_id, result):
    """Вставляет этап рассмотрения в таблицу plans_stages"""
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO plans_stages (plan_id, stage_type_id, instance_id, result)
            VALUES (%s, %s, %s, %s);
        """, (plan_id, stage_type_id, instance_id, result))
        conn.commit()

# Функция поиска карточек законопроектов и выявления строк для парсинга
async def parse_page(page, conn):
    await page.wait_for_selector('div.obj_item', state='attached')
    
    cards = await page.locator('div.obj_item[data-clickopen]').all()
    
    unique_cards = {}
    for card in cards:
        link_path = await card.get_attribute('data-clickopen')
        if link_path:
            unique_cards[link_path] = card

    print(f"Всего карточек на странице: {len(unique_cards)}")
    
    saved_count = 0

    for link_path, card in unique_cards.items():
        # Чтение всего текста с карточки
        card_text = await card.inner_text()
        
        # Поиск архивных
        if 'в архиве' in card_text.lower():
            continue

        source_url = f"https://sozd.duma.gov.ru{link_path}"
        number = link_path.split('/')[-1]

        # Разделение строк и удаление пустых
        lines = [line.strip() for line in card_text.split('\n') if line.strip()]
        title = ""
        status = ""
        
        # Чтение строк в карточке законопроекта
        for line in lines:
            # Дата регистрации - это статус законопроекта
            if "Зарегистрирован" in line:
                status = line
            # Название законопроекта
            elif len(line) > 15 and number not in line:
                # Очистка от кавычек по краям
                cleaned_line = line.strip('"').strip('«').strip('»').strip('“').strip('”').strip()
                # Запись названия (если строк несколько, берётся самая длинная)
                if len(cleaned_line) > len(title):
                    title = cleaned_line

        if not title:
            title = "Не найдено"

        print(f"Закон №{number} | Название: {title[:45]}...")

        plan_data = {
            'number': number,
            'title': title,
            'status': status,
            'source_url': source_url
        }
        insert_plan(conn, plan_data)
        
        saved_count += 1
        
        if saved_count % 10 == 0:
            print(f"Сохранено {saved_count} законов...")
           
    print(f"--- Итог страницы: сохранено {saved_count} законов (пропущено архивных: {len(unique_cards) - saved_count}) ---")

# Функция самого парсинга
async def main():
    conn = get_db_connection()
    
    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch(headless=False, channel="chrome")
        except Exception:
            browser = await p.chromium.launch(headless=False)
            
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800}
        )
        page = await context.new_page()
        
        total_pages = 147  # Кол-во страниц для парсинга
        
        for page_num in range(1, total_pages + 1):
            print(f"--- Парсинг страницы {page_num} из {total_pages} ---")
            
            url = f"https://sozd.duma.gov.ru/oz?b%5BClassOfTheObjectLawmakingId%5D=1&count_items=250&page={page_num}"
            
            # Загрузка страницы
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            
            # Таймер ожидания перед парсингом
            await page.wait_for_timeout(7000) 
            
            html_content = await page.content()
            if 'obj_item' not in html_content:
                print(f"Внимание! На странице {page_num} в HTML-коде нет класса 'obj_item'.")
                await page.screenshot(path=f"error_html_{page_num}.png")
                continue

            # Запуск парсинга
            await parse_page(page, conn)
            
            print(f"Страница {page_num} успешно обработана.")
            
            await page.wait_for_timeout(2000)

        await browser.close()
        
    conn.close()

if __name__ == "__main__":
    asyncio.run(main())