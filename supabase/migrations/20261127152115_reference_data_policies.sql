
-- Allow public read access to reference data

CREATE POLICY "Public can read generations"
ON public.generations
FOR SELECT
TO anon, authenticated
USING (true);

CREATE POLICY "Public can read types"
ON public.types
FOR SELECT
TO anon, authenticated
USING (true);

CREATE POLICY "Public can read abilities"
ON public.abilities
FOR SELECT
TO anon, authenticated
USING (true);

CREATE POLICY "Public can read moves"
ON public.moves
FOR SELECT
TO anon, authenticated
USING (true);

CREATE POLICY "Public can read pokemon species"
ON public.pokemon_species
FOR SELECT
TO anon, authenticated
USING (true);

CREATE POLICY "Public can read pokemon forms"
ON public.pokemon_forms
FOR SELECT
TO anon, authenticated
USING (true);

CREATE POLICY "Public can read species abilities"
ON public.pokemon_species_abilities
FOR SELECT
TO anon, authenticated
USING (true);
