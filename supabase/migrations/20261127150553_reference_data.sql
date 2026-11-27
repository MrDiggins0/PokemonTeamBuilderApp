
-- ==========================================
-- POKEMON TEAM BUILDER
-- Migration 001: Reference Data
-- ==========================================

-- Generations
CREATE TABLE public.generations (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

-- Pokemon types
CREATE TABLE public.types (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

-- Pokemon abilities
CREATE TABLE public.abilities (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT
);

-- Pokemon moves
CREATE TABLE public.moves (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    type_id INTEGER REFERENCES public.types(id),
    power INTEGER,
    accuracy INTEGER,
    pp INTEGER,
    damage_class TEXT,
    description TEXT
);

-- Pokemon species
CREATE TABLE public.pokemon_species (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    generation_id INTEGER REFERENCES public.generations(id)
);

-- Pokemon forms
CREATE TABLE public.pokemon_forms (
    id INTEGER PRIMARY KEY,
    species_id INTEGER NOT NULL
        REFERENCES public.pokemon_species(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    is_default BOOLEAN DEFAULT FALSE,
    UNIQUE (species_id, name)
);

-- Pokemon abilities by species/form
CREATE TABLE public.pokemon_species_abilities (
    species_id INTEGER NOT NULL
        REFERENCES public.pokemon_species(id) ON DELETE CASCADE,
    ability_id INTEGER NOT NULL
        REFERENCES public.abilities(id),
    is_hidden BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (species_id, ability_id)
);

-- Indexes for common lookups
CREATE INDEX idx_pokemon_species_name
    ON public.pokemon_species(name);

CREATE INDEX idx_pokemon_forms_species
    ON public.pokemon_forms(species_id);

CREATE INDEX idx_moves_type
    ON public.moves(type_id);
