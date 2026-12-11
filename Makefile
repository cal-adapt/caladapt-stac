format:
	uv run black .

build:
	uv export --no-group dev --no-group ingestion --no-hashes -o app/requirements.txt
	sam build --use-container --cached --parallel

deploy: build
	sam deploy --profile era-de

run:
	uv run python -m uvicorn app.main:app --reload

queryables:
	uv run python -m scripts.register_queryables

clim-prof:
	uv run python -m scripts.ingest_climate_profiles
	uv run python -m scripts.register_queryables --collection typical-met-year
	uv run python -m scripts.register_queryables --collection standard-year
	uv run python -m scripts.register_queryables --collection xmy-persist
	uv run python -m scripts.register_queryables --collection xmy-shock
	$(MAKE) invalidate-search-cache

loca2-county:
	uv run python -m scripts.ingest_loca2_county
	uv run python -m scripts.register_queryables --collection loca2-county
	$(MAKE) invalidate-search-cache

loca2:
	uv run python -m scripts.ingest_loca2
	uv run python -m scripts.register_queryables --collection loca2
	$(MAKE) invalidate-search-cache

wrf-ucla:
	uv run python -m scripts.ingest_wrf_ucla
	uv run python -m scripts.register_queryables --collection wrf-ucla
	$(MAKE) invalidate-search-cache

# CloudFront distribution fronting stac.cal-adapt.org. Its cache policy
# (CachingOptimizedQueryParams) caches /search responses for up to 7 days
# keyed on the full query string, including ones with 0 results. Ingesting
# a brand-new collection after a client has already searched for it (and
# gotten cached as empty) leaves that exact query stuck returning nothing
# until this is invalidated. /collections responses are cached the same way,
# so re-ingested collection metadata (titles, keywords) stays stale without
# invalidating them too. Every ingest target runs this at the end, so
# STAC Browser and the website see changes right away.
STAC_CLOUDFRONT_DISTRIBUTION_ID := E2ON6INEGWTHQ1

invalidate-search-cache:
	aws cloudfront create-invalidation \
		--distribution-id $(STAC_CLOUDFRONT_DISTRIBUTION_ID) \
		--paths "/search*" "/collections*" \
		--profile era-de

eh-metrics-mm-boundary-csv:
	uv run python -m scripts.ingest_wrf_extreme_heat_tool_boundary_csv
	uv run python -m scripts.register_queryables --collection eh-metrics-mm-boundary-csv
	$(MAKE) invalidate-search-cache

hdd-cdd-metrics-mm-boundary-csv:
	uv run python -m scripts.ingest_wrf_hdd_cdd_tool_boundary_csv
	uv run python -m scripts.register_queryables --collection hdd-cdd-metrics-mm-boundary-csv
	$(MAKE) invalidate-search-cache

acp-boundary-csv:
	uv run python -m scripts.ingest_annual_climate_projections_boundary_csv
	uv run python -m scripts.register_queryables --collection acp-boundary-csv
	$(MAKE) invalidate-search-cache

hwf-metrics-mm-boundary-csv:
	uv run python -m scripts.ingest_wrf_heat_wave_frequency_boundary_csv
	uv run python -m scripts.register_queryables --collection hwf-metrics-mm-boundary-csv
	$(MAKE) invalidate-search-cache

hwl-metrics-mm-boundary-csv:
	uv run python -m scripts.ingest_wrf_heat_wave_length_boundary_csv
	uv run python -m scripts.register_queryables --collection hwl-metrics-mm-boundary-csv
	$(MAKE) invalidate-search-cache

ehs-metrics-mm-boundary-csv:
	uv run python -m scripts.ingest_wrf_extreme_heat_season_boundary_csv
	uv run python -m scripts.register_queryables --collection ehs-metrics-mm-boundary-csv
	$(MAKE) invalidate-search-cache

wrf-derived-vars:
	uv run python -m scripts.ingest_wrf_derived_vars
	uv run python -m scripts.register_queryables --collection wrf-derived-vars
	$(MAKE) invalidate-search-cache

wrf-climate-metrics-map:
	uv run python -m scripts.ingest_wrf_climate_metrics_map
	uv run python -m scripts.register_queryables --collection wrf-climate-metrics-map
	$(MAKE) invalidate-search-cache

hadisd:
	uv run python -m scripts.ingest_hadisd
	uv run python -m scripts.register_queryables --collection hadisd
	$(MAKE) invalidate-search-cache

hdp:
	uv run python -m scripts.ingest_hdp
	uv run python -m scripts.register_queryables --collection historical-data-platform
	$(MAKE) invalidate-search-cache

ren:
	uv run python -m scripts.ingest_ren
	uv run python -m scripts.register_queryables --collection pv-generation
	uv run python -m scripts.register_queryables --collection wind-generation
	$(MAKE) invalidate-search-cache

sup3rcc:
	uv run python -m scripts.ingest_sup3rcc
	uv run python -m scripts.register_queryables --collection sup3rcc
	$(MAKE) invalidate-search-cache

slr:
	uv run python -m scripts.ingest_sea_level
	uv run python -m scripts.register_queryables --collection sea-level-projections
	$(MAKE) invalidate-search-cache

geometries:
	uv run python -m scripts.generate_geometries
