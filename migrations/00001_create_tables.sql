-- +goose Up
-- Создание таблиц
-- Справочник стадий законопроектов
CREATE TABLE IF NOT EXISTS stage_types (
    id   SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS instances (
    id   SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);


CREATE TABLE IF NOT EXISTS plans (
    id          SERIAL PRIMARY KEY,
    number      VARCHAR(50) UNIQUE NOT NULL,
    title       TEXT NOT NULL,
    status      TEXT,
    source_url  TEXT
);


CREATE TABLE IF NOT EXISTS plans_stages (
    id            SERIAL PRIMARY KEY,
    plan_id       INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    stage_type_id INTEGER REFERENCES stage_types(id), -- Связи стадий 
    instance_id   INTEGER REFERENCES instances(id), -- Связи инстанций
    result        TEXT
);

-- +goose Down
-- Откат миграции
DROP TABLE IF EXISTS plans_stages;
DROP TABLE IF EXISTS plans;
DROP TABLE IF EXISTS instances;
DROP TABLE IF EXISTS stage_types;