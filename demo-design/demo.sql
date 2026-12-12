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

INSERT INTO demo_case VALUES ('SYN-001', '2026-12-08', 'Контролен преглед');
INSERT INTO document VALUES ('SYN-001-1', 'SYN-001', '2026-11-29', 'specialist_note', 'Белешка од преглед — Кардиологија', 'Се жали на гушење при напор, навечер не може да лежи рамно, отоци на нозе. Хронична срцева слабост, ЕФ 32%, ХББ 3а. На отпуст препишувам еплереон 25 мг наутро, контрола на К и креатинин.', NULL);
INSERT INTO document VALUES ('SYN-001-2', 'SYN-001', '2026-12-02', 'specialist_note', 'Белешка од преглед — Кардиологија', 'Пациентот е на контрола по отпуст, вели полесно дише и помалку му отекуваат нозете. Редовно зема еплереон 25 мг наутро. Хронична срцева слабост и ХББ 3а, контрола на К и креатинин.', NULL);

INSERT INTO demo_case VALUES ('SYN-002', '2026-12-08', 'Контролен преглед');
INSERT INTO document VALUES ('SYN-002-1', 'SYN-002', '2026-11-20', 'specialist_note', 'Белешка од преглед — Кардиологија', 'Pacientkata se zali na zamor pri odenje. Ima hronicna srceva slabost i AF, vika deka pie eplerenon 25 mg na sabajle. Kontrola na K pri sledno doagjanje.', NULL);
INSERT INTO document VALUES ('SYN-002-2', 'SYN-002', '2026-12-04', 'specialist_note', 'Белешка од преглед — Нефрологија', 'Dojde so slabost i gadenje, namalen vnes na tecnosti. K 6,1 pri priem, HBB 3b so akutno bubrezno ostetuvanje. Eplerenonot e prekinat na priem, ne e vraten pri otpust. Na otpust K 4,8, kontrola za edna nedela.', NULL);

INSERT INTO demo_case VALUES ('SYN-003', '2026-12-08', 'Контролен преглед');
INSERT INTO document VALUES ('SYN-003-1', 'SYN-003', '2026-10-15', 'specialist_note', 'Белешка од преглед — Кардиологија', 'На преглед поради замор и отоци околу глуждовите. Срцева слабост од порано. Препишувам Eplerenone Sandoz 25 мг наутро.', NULL);
INSERT INTO document VALUES ('SYN-003-2', 'SYN-003', '2026-12-07', 'specialist_note', 'Белешка од преглед — Пулмологија', 'Се жали на кашлица со секрет и температура, на РТГ инфилтрат десно долу. Позната срцева слабост и ХББ 3а. Во стар извештај има Eplerenone Sandoz, тука не му е даван. Пациентот не знае што зема дома, ќерката не може да потврди дали уште зема eplerenone. Да ги донесат лековите на следна контрола.', NULL);

COMMIT;
