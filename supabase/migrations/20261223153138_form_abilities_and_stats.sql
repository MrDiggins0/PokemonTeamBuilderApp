CREATE TABLE public.pokemon_form_abilities (
    pokemon_form_id INTEGER NOT NULL
        REFERENCES public.pokemon_forms(id) ON DELETE CASCADE,
    ability_id INTEGER NOT NULL
        REFERENCES public.abilities(id),
    is_hidden BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (pokemon_form_id, ability_id)
);

CREATE TABLE public.pokemon_form_stats (
    pokemon_form_id INTEGER NOT NULL
        REFERENCES public.pokemon_forms(id) ON DELETE CASCADE,
    stat_name TEXT NOT NULL,
    base_stat INTEGER NOT NULL,
    PRIMARY KEY (pokemon_form_id, stat_name)
);

ALTER TABLE public.pokemon_form_abilities ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pokemon_form_stats ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Public read access"
ON public.pokemon_form_abilities
FOR SELECT TO anon, authenticated
USING (true);

CREATE POLICY "Public read access"
ON public.pokemon_form_stats
FOR SELECT TO anon, authenticated
USING (true);