"""ingest_wrf_ucla.py

Ingest UCLA WRF dynamically downscaled zarr data into pgSTAC.

Workflow:
1. List S3 keys under the WRF UCLA prefix
2. Parse store prefixes to extract metadata
3. Build one pystac Item per zarr store (one per variable)
4. Load directly into pgSTAC

Each item represents one variable for a given model, scenario,
temporal frequency, and spatial grid.

S3 path structure:
    wrf/ucla/{source_id}/{experiment_id}/{table_id}/{variable_id}/{grid_label}/

Usage:
    uv run python -m scripts.ingest_wrf_ucla

Requires:
    - AWS credentials with read access to the cadcat S3 bucket
    - PGDSN environment variable with a valid PostgreSQL DSN
"""

from datetime import datetime, timezone

import pystac

from scripts.constants import (
    BUCKET_CADCAT,
    CALADAPT_DATA_LICENSE,
    ICON_BASE_URL,
    PGDSN,
    WRF_UCLA_GRID_BBOXES,
    WRF_UCLA_PREFIX,
    WRF_VARIABLE_LABELS,
    COLLECTION_KEYWORDS,
    WRF_RELATED_LINKS,
)
from scripts.utils import (
    add_related_links,
    bbox_to_geometry,
    list_zarr_stores,
    load_direct,
)

# UCLA source_ids (as they appear in S3 paths) without a-priori bias adjustment
UCLA_NON_BA_SOURCE_IDS = {"fgoals-g3", "cnrm-esm2-1", "cesm2", "ensmean"}

# The runs start on September 1 and end on August 31
HISTORICAL_DATE_RANGE = (
    datetime(1980, 9, 1, tzinfo=timezone.utc),
    datetime(2014, 8, 31, tzinfo=timezone.utc),
)
SSP_DATE_RANGE = (
    datetime(2014, 9, 1, tzinfo=timezone.utc),
    datetime(2100, 8, 31, tzinfo=timezone.utc),
)
EXPERIMENT_DATE_RANGES = {
    "historical": HISTORICAL_DATE_RANGE,
    "ssp245": SSP_DATE_RANGE,
    "ssp370": SSP_DATE_RANGE,
    "ssp585": SSP_DATE_RANGE,
}
# ERA5 has two runs with their own dates
ERA5_DATE_RANGES = {
    "historical": (
        datetime(1950, 9, 1, tzinfo=timezone.utc),
        datetime(2021, 8, 31, tzinfo=timezone.utc),
    ),
    "reanalysis": (
        datetime(1980, 9, 1, tzinfo=timezone.utc),
        datetime(2020, 8, 31, tzinfo=timezone.utc),
    ),
}


def parse_wrf_ucla_store(store_prefix):
    """
    Parse a WRF UCLA zarr store S3 prefix into components.

    Parameters
    ----------
    store_prefix : str
        S3 prefix for a zarr store,
        e.g. wrf/ucla/cesm2/historical/1hr/lwdnb/d03/

    Returns
    -------
    dict
        Parsed components: source_id, experiment_id, table_id,
        variable_id, grid_label, path.
    """
    # wrf/ucla/{source_id}/{experiment_id}/{table_id}/{variable_id}/{grid_label}/
    inner = store_prefix.removeprefix(WRF_UCLA_PREFIX)
    source_id, experiment_id, table_id, variable_id, grid_label, *_ = inner.split("/")
    return {
        "source_id": source_id,
        "experiment_id": experiment_id,
        "table_id": table_id,
        "variable_id": variable_id,
        "grid_label": grid_label,
        "path": f"s3://{BUCKET_CADCAT}/{store_prefix}",
    }


def build_wrf_ucla_collection():
    """
    Build a pystac Collection for UCLA WRF dynamically downscaled zarr data.

    Builds one item per zarr store (one per variable) with variable_id
    as a queryable property.

    Returns
    -------
    pystac.Collection
    """
    THUMBNAIL_URL = f"{ICON_BASE_URL}wrf_t2_d03_2030.gif"

    collection = pystac.Collection(
        id="wrf-ucla",
        title="WRF",
        keywords=COLLECTION_KEYWORDS["wrf-ucla"],
        extra_fields={
            "caladapt:spatial_type": "grid",
            "caladapt:source": "wrf",
        },
        description=(
            "Dynamically downscaled climate projections for the western United "
            "States using the Weather Research & Forecasting Model (WRF). Includes "
            "hourly, daily and monthly data from 8 CMIP6 models at 45 km, 9 km "
            "(WECC region) and 3 km (California) resolution for 1980–2100, mostly "
            "under SSP3-7.0, plus a WRF-ERA5 historical reanalysis."
        ),
        license=CALADAPT_DATA_LICENSE,
        providers=[
            pystac.Provider(
                name="Cal-Adapt",
                roles=[pystac.ProviderRole.HOST, pystac.ProviderRole.PROCESSOR],
                url="https://cal-adapt.org/",
            ),
            pystac.Provider(
                name="UCLA",
                roles=[pystac.ProviderRole.PRODUCER],
                url="https://www.energy.ca.gov/sites/default/files/2024-06/02_DynamicalDownscaling_DataJustificationMemo_Rahimi_Adopted_v2May2024_ada.pdf",
            ),
        ],
        extent=pystac.Extent(
            spatial=pystac.SpatialExtent(bboxes=list(WRF_UCLA_GRID_BBOXES.values())),
            temporal=pystac.TemporalExtent(
                intervals=[
                    [
                        ERA5_DATE_RANGES["historical"][0],
                        SSP_DATE_RANGE[1],
                    ]
                ]
            ),
        ),
    )

    collection.add_asset(
        "thumbnail",
        pystac.Asset(
            href=THUMBNAIL_URL,
            media_type="image/gif",
            roles=["thumbnail"],
            title="WRF t2 animated preview",
        ),
    )

    # depth=5: source_id/experiment_id/table_id/variable_id/grid_label
    print("  Listing zarr stores...")
    seen_variables: set[str] = set()
    for i, store_prefix in enumerate(
        list_zarr_stores(WRF_UCLA_PREFIX, BUCKET_CADCAT, depth=5)
    ):
        if i % 50 == 0 and i > 0:
            print(f"  {i} stores found...")
        parsed = parse_wrf_ucla_store(store_prefix)

        source_id = parsed["source_id"]
        experiment_id = parsed["experiment_id"]
        table_id = parsed["table_id"]
        variable_id = parsed["variable_id"]
        grid_label = parsed["grid_label"]

        # "all" stores are UCLA's raw multi-variable WRF output (T2, PSFC, ...),
        # some for models we don't publish. Only per-variable stores are cataloged.
        if variable_id == "all":
            continue

        seen_variables.add(variable_id)
        item_id = f"wrf-ucla-{source_id}-{experiment_id}-{table_id}-{variable_id}-{grid_label}"

        date_ranges = (
            ERA5_DATE_RANGES if source_id == "era5" else EXPERIMENT_DATE_RANGES
        )
        start_dt, end_dt = date_ranges[experiment_id]
        # This one ERA5 variable covers fewer years than the rest of its run
        if (source_id, experiment_id, variable_id, grid_label) == (
            "era5",
            "historical",
            "etrans_sfc",
            "d03",
        ):
            start_dt, end_dt = HISTORICAL_DATE_RANGE

        bbox = WRF_UCLA_GRID_BBOXES.get(grid_label, WRF_UCLA_GRID_BBOXES["d02"])
        props = {
            "cmip6:activity_id": "WRF",
            "cmip6:institution_id": "UCLA",
            "cmip6:source_id": source_id,
            "cmip6:experiment_id": experiment_id,
            "cmip6:table_id": table_id,
            "variable_id": variable_id,
            "cmip6:grid_label": grid_label,
            "bias_adjusted": source_id not in UCLA_NON_BA_SOURCE_IDS,
            "start_datetime": start_dt.isoformat(),
            "end_datetime": end_dt.isoformat(),
        }
        item = pystac.Item(
            id=item_id,
            geometry=bbox_to_geometry(bbox),
            bbox=bbox,
            datetime=None,
            properties=props,
        )
        item.add_asset(
            "data",
            pystac.Asset(href=parsed["path"], media_type="application/vnd+zarr"),
        )
        collection.add_item(item)

    collection.extra_fields["caladapt:variable_labels"] = {
        var: WRF_VARIABLE_LABELS.get(var, var) for var in seen_variables
    }
    add_related_links(collection, WRF_RELATED_LINKS)
    return collection


def main():
    print("  Building WRF UCLA collection...")
    collection = build_wrf_ucla_collection()
    print("  Loading directly into pgSTAC...")
    load_direct(collection, PGDSN)


if __name__ == "__main__":
    main()
