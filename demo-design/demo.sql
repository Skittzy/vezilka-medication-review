-- Load into an empty SQLite database. All charts and dates are fictional.
PRAGMA foreign_keys = ON;
BEGIN;

CREATE TABLE ingredient (
    id TEXT PRIMARY KEY NOT NULL,
    name_mk TEXT NOT NULL
);
CREATE TABLE product (
    id TEXT PRIMARY KEY NOT NULL,
    name_mk TEXT NOT NULL,
    ingredient_id TEXT NOT NULL REFERENCES ingredient(id),
    register_url TEXT NOT NULL
);
-- One directional check, for the specific proposed product whose label was read.
CREATE TABLE interaction_rule (
    id TEXT PRIMARY KEY NOT NULL,
    proposed_product_id TEXT NOT NULL REFERENCES product(id),
    concurrent_ingredient_id TEXT NOT NULL REFERENCES ingredient(id),
    finding_mk TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_section TEXT NOT NULL,
    source_checked_on TEXT NOT NULL,
    UNIQUE (proposed_product_id, concurrent_ingredient_id)
);
CREATE TABLE demo_case (
    id TEXT PRIMARY KEY NOT NULL,
    encounter_date TEXT NOT NULL,
    context_mk TEXT NOT NULL
);
CREATE TABLE document (
    id TEXT PRIMARY KEY NOT NULL,
    case_id TEXT NOT NULL REFERENCES demo_case(id),
    document_date TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('prescription', 'specialist_note')),
    title_mk TEXT NOT NULL,
    text_mk TEXT NOT NULL,
    prescribed_product_id TEXT REFERENCES product(id),
    CHECK ((kind = 'prescription') = (prescribed_product_id IS NOT NULL))
);

INSERT INTO ingredient VALUES
    ('spironolactone', 'спиронолактон'), ('eplerenone', 'еплеренон');
INSERT INTO product VALUES
    ('53907', 'СПИРОНОЛАКТОН', 'spironolactone',
     'https://lekovi.zdravstvo.gov.mk/drugsregister/detailview/53907'),
    ('2867467824', 'ЕПЛЕРЕНОН САНДОЗ', 'eplerenone',
     'https://lekovi.zdravstvo.gov.mk/drugsregister/detailview/2867467824');
INSERT INTO interaction_rule VALUES
    ('R1', '53907', 'eplerenone',
     'Истовремената употреба на спиронолактон и еплеренон е контраиндицирана.',
     'https://lekovi.zdravstvo.gov.mk/drugsregister.detaileddrugsregistercomponent%3Adownloadguide/53907?t%3Aac=detailview%2F53907#page=3',
     '4.3', '2026-12-08');

INSERT INTO demo_case VALUES
    ('A', '2026-12-08', 'Контролен преглед. Во досието се наведени срцева слабост и хронична бубрежна болест.'),
    ('B', '2026-12-08', 'Контролен преглед. Во досието се наведени срцева слабост и хронична бубрежна болест.'),
    ('C', '2026-12-08', 'Контролен преглед. Во досието се наведени срцева слабост и хронична бубрежна болест.');
INSERT INTO document
    SELECT id || '-1', id, '2026-10-15', 'prescription', 'Електронски рецепт',
           'Издаден е рецепт за ЕПЛЕРЕНОН САНДОЗ.', '2867467824'
    FROM demo_case;
INSERT INTO document VALUES
    ('A-2', 'A', '2026-12-08', 'specialist_note', 'Контролен преглед',
     'Разговарано со пациентот за тековната терапија. Потврдува дека сè уште зема еплеренон.', NULL),
    ('B-2', 'B', '2026-12-08', 'specialist_note', 'Контролен преглед',
     'Еплеренон е прекинат во ноември. Пациентот потврдува дека оттогаш не го зема.', NULL),
    ('C-2', 'C', '2026-12-08', 'specialist_note', 'Контролен преглед',
     'Пациентот не го носи списокот со терапија. Не е утврдено дали сè уште зема еплеренон.', NULL);
COMMIT;
