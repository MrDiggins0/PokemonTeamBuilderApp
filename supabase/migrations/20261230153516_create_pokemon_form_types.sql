CREATE TABLE pokemon_form_types (
    pokemon_form_id integer NOT NULL REFERENCES pokemon_forms(id) ON DELETE CASCADE,
    type_id integer NOT NULL REFERENCES types(id),
    slot smallint NOT NULL CHECK (slot IN (1, 2)),
    PRIMARY KEY (pokemon_form_id, slot),
    UNIQUE (pokemon_form_id, type_id)
);

ALTER TABLE pokemon_form_types ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Public read access" ON pokemon_form_types
    FOR SELECT USING (true);
