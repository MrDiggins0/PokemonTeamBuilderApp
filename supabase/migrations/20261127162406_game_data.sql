-- =========================================
-- GAMES
-- =========================================

CREATE TABLE public.games (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    generation_id INTEGER REFERENCES public.generations(id),
    version_group_id INTEGER,
    region TEXT
);

-- =========================================
-- VERSION GROUPS
-- =========================================

CREATE TABLE public.version_groups (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    generation_id INTEGER REFERENCES public.generations(id)
);

ALTER TABLE public.games
ADD CONSTRAINT fk_games_version_group
FOREIGN KEY (version_group_id)
REFERENCES public.version_groups(id);

-- =========================================
-- GAME AVAILABILITY
-- One row per obtainable Pokémon form per game
-- =========================================

CREATE TABLE public.game_availability (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES public.games(id) ON DELETE CASCADE,
    pokemon_form_id INTEGER NOT NULL REFERENCES public.pokemon_forms(id),

    UNIQUE (game_id, pokemon_form_id)
);

-- =========================================
-- GAME ACQUISITION METHODS
-- Allows multiple ways to obtain the same form
-- =========================================

CREATE TABLE public.game_acquisition_methods (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    game_id TEXT NOT NULL,
    pokemon_form_id INTEGER NOT NULL,
    acquisition_method TEXT NOT NULL,
    notes TEXT,
    source TEXT,

    FOREIGN KEY (game_id, pokemon_form_id)
        REFERENCES public.game_availability(game_id, pokemon_form_id)
        ON DELETE CASCADE,

    UNIQUE (game_id, pokemon_form_id, acquisition_method)
);

-- =========================================
-- LOCATIONS
-- =========================================

CREATE TABLE public.locations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES public.games(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    parent_location_id BIGINT REFERENCES public.locations(id),

    UNIQUE (game_id, name)
);

-- =========================================
-- ENCOUNTERS
-- =========================================

CREATE TABLE public.encounters (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES public.games(id) ON DELETE CASCADE,
    location_id BIGINT REFERENCES public.locations(id),
    pokemon_form_id INTEGER NOT NULL REFERENCES public.pokemon_forms(id),
    method TEXT NOT NULL,
    min_level INTEGER,
    max_level INTEGER,
    notes TEXT,
    source TEXT,

    FOREIGN KEY (game_id, pokemon_form_id)
        REFERENCES public.game_availability(game_id, pokemon_form_id)
        ON DELETE CASCADE,

    CHECK (
        min_level IS NULL
        OR max_level IS NULL
        OR min_level <= max_level
    )
);

-- =========================================
-- POKÉMON LEARNSETS
-- =========================================

CREATE TABLE public.pokemon_learnsets (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES public.games(id) ON DELETE CASCADE,
    pokemon_form_id INTEGER NOT NULL REFERENCES public.pokemon_forms(id),
    move_id INTEGER NOT NULL REFERENCES public.moves(id),
    learn_method TEXT NOT NULL,
    level INTEGER,
    source TEXT,

    FOREIGN KEY (game_id, pokemon_form_id)
        REFERENCES public.game_availability(game_id, pokemon_form_id)
        ON DELETE CASCADE,

    UNIQUE (game_id, pokemon_form_id, move_id, learn_method, level)
);

-- =========================================
-- INDEXES
-- =========================================

CREATE INDEX idx_games_generation
    ON public.games(generation_id);

CREATE INDEX idx_games_version_group
    ON public.games(version_group_id);

CREATE INDEX idx_game_availability_game
    ON public.game_availability(game_id);

CREATE INDEX idx_game_availability_form
    ON public.game_availability(pokemon_form_id);

CREATE INDEX idx_game_acquisition_methods_game_form
    ON public.game_acquisition_methods(game_id, pokemon_form_id);

CREATE INDEX idx_locations_game
    ON public.locations(game_id);

CREATE INDEX idx_encounters_game_location
    ON public.encounters(game_id, location_id);

CREATE INDEX idx_encounters_form
    ON public.encounters(pokemon_form_id);

CREATE INDEX idx_learnsets_game_form
    ON public.pokemon_learnsets(game_id, pokemon_form_id);

CREATE INDEX idx_learnsets_move
    ON public.pokemon_learnsets(move_id);

-- =========================================
-- ROW LEVEL SECURITY
-- =========================================

ALTER TABLE public.games ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.version_groups ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.game_availability ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.game_acquisition_methods ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.locations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.encounters ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pokemon_learnsets ENABLE ROW LEVEL SECURITY;

-- =========================================
-- PUBLIC READ POLICIES
-- =========================================

CREATE POLICY "Public can read games"
ON public.games
FOR SELECT TO anon, authenticated
USING (true);

CREATE POLICY "Public can read version groups"
ON public.version_groups
FOR SELECT TO anon, authenticated
USING (true);

CREATE POLICY "Public can read game availability"
ON public.game_availability
FOR SELECT TO anon, authenticated
USING (true);

CREATE POLICY "Public can read acquisition methods"
ON public.game_acquisition_methods
FOR SELECT TO anon, authenticated
USING (true);

CREATE POLICY "Public can read locations"
ON public.locations
FOR SELECT TO anon, authenticated
USING (true);

CREATE POLICY "Public can read encounters"
ON public.encounters
FOR SELECT TO anon, authenticated
USING (true);

CREATE POLICY "Public can read Pokémon learnsets"
ON public.pokemon_learnsets
FOR SELECT TO anon, authenticated
USING (true);