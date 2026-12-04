"""utils.py

Shared utilities for building and ingesting STAC items from S3.

"""

import boto3
import pystac
from datetime import datetime, timezone

s3 = boto3.client("s3")


def bbox_to_geometry(bbox):
    """
    Convert a [west, south, east, north] bbox to a GeoJSON Polygon dict.
    """
    west, south, east, north = bbox
    return {
        "type": "Polygon",
        "coordinates": [
            [[west, south], [east, south], [east, north], [west, north], [west, south]]
        ],
    }


def add_related_links(collection, links):
    """
    Add `related` links to a collection from (title, href, media_type) tuples.

    The media type matters: without one, STAC Browser treats a related link as
    possible STAC and tries to open it inside the browser.
    """
    for title, href, media_type in links:
        collection.add_link(
            pystac.Link(rel="related", target=href, media_type=media_type, title=title)
        )


def list_zarr_stores(prefix, bucket, depth):
    """
    List Zarr store paths at a fixed directory depth using delimiter-based listing.

    Much faster than list_keys for Zarr data — navigates S3 "directories" level
    by level without listing individual chunk files.

    Parameters
    ----------
    prefix : str
        S3 prefix to start from, e.g. "wrf/" or "loca2/ucsd/".
    bucket : str
        S3 bucket name.
    depth : int
        Number of directory levels to descend before yielding paths.

    Yields
    ------
    str
        S3 prefix for each Zarr store, e.g. "wrf/ucla/cesm2/historical/1hr/pr/d03/".
    """
    if depth == 0:
        yield prefix
        return
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix, Delimiter="/"):
        for cp in page.get("CommonPrefixes", []):
            yield from list_zarr_stores(cp["Prefix"], bucket, depth - 1)


def list_keys(prefix, bucket):
    """
    List all S3 keys under a prefix, yielding (key, size) tuples.

    Parameters
    ----------
    prefix : str
        S3 prefix to list.
    bucket : str
        S3 bucket name.

    Yields
    ------
    tuple[str, int]
        (S3 object key, file size in bytes)
    """
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            yield obj["Key"], obj["Size"]


# Item properties never worth summarizing: dates, coordinates and file sizes are
# per-item values, and the collection extent already covers the date/space range.
SUMMARY_SKIP_PROPERTIES = {
    "datetime",
    "start_datetime",
    "end_datetime",
    "created",
    "updated",
    "title",
    "lat",
    "lon",
    "file:size",
}

# Properties with more distinct values than this (station IDs, county codes,
# elevations) are per-item identifiers, not useful as a summary list.
MAX_SUMMARY_VALUES = 100


def build_summaries(items):
    """
    Build a collection's summaries: the distinct values of each categorical
    item property, e.g. {"cmip6:source_id": ["ec-earth3", "miroc6", ...]}.

    Parameters
    ----------
    items : list of pystac.Item

    Returns
    -------
    pystac.Summaries
    """
    values = {}
    for item in items:
        for key, value in item.properties.items():
            if key in SUMMARY_SKIP_PROPERTIES or value is None:
                continue
            if isinstance(value, dict):
                continue
            # A list property (e.g. loca2-county's variable_id) contributes each element
            elements = value if isinstance(value, list) else [value]
            values.setdefault(key, set()).update(elements)

    # pystac drops lists of maxcount or more values when serializing (default 25)
    return pystac.Summaries(
        {key: sorted(vals, key=str) for key, vals in sorted(values.items())},
        maxcount=MAX_SUMMARY_VALUES,
    )


def load_direct(collection, dsn):
    """Load a collection and its items directly into pgSTAC via pypgstac bulk loader.

    Much faster than post_items for large datasets — bypasses HTTP entirely and
    uses SQL COPY to insert items in bulk.

    Parameters
    ----------
    collection : pystac.Collection
    dsn : str
        PostgreSQL DSN, e.g. postgresql://user:pass@host:5432/db?sslmode=require
    """
    from pypgstac.db import PgstacDB
    from pypgstac.load import Loader, Methods

    items = list(collection.get_items())
    collection.summaries = build_summaries(items)

    collection_dict = collection.to_dict()
    collection_dict["links"] = [
        l for l in collection_dict.get("links", []) if l.get("href")
    ]

    print(f"  Loading {len(items)} items directly into pgSTAC...")

    def _iter_items():
        for item in items:
            d = item.to_dict()
            if "links" in d:
                d["links"] = [l for l in d["links"] if l.get("href") is not None]
            yield d

    with PgstacDB(dsn=dsn) as db:
        loader = Loader(db=db)
        loader.load_collections(iter([collection_dict]), insert_mode=Methods.upsert)
        loader.load_items(_iter_items(), insert_mode=Methods.upsert)
        db.run_queued()

    print(f"  Done — {len(items)} items loaded.")


def build_item(
    item_id,
    props,
    href,
    bucket,
    media_type,
    geometry=None,
    bbox=None,
    item_datetime=None,
    asset_key="data",
    file_size=None,
):
    """
    Build a pystac Item.

    Parameters
    ----------
    item_id : str
        Unique item ID.
    props : dict
        Item properties.
    href : str
        S3 key for the asset.
    bucket : str
        S3 bucket name.
    media_type : str
        Media type of the asset (e.g. "text/csv", "application/octet-stream",
        "application/netcdf", "application/vnd+zarr").
    geometry : dict, optional
        GeoJSON geometry. Defaults to None for point/station-based data.
    bbox : list, optional
        Bounding box [west, south, east, north]. Defaults to None.
    item_datetime : datetime or None, optional
        Item datetime. Defaults to current UTC time if not provided. Pass None
        explicitly when start_datetime/end_datetime are set in props instead.

    Returns
    -------
    pystac.Item
    """
    if file_size is not None:
        props["file:size"] = file_size

    item = pystac.Item(
        id=item_id,
        geometry=geometry,
        bbox=bbox,
        datetime=item_datetime or datetime.now(timezone.utc),
        properties=props,
    )
    item.add_asset(
        asset_key,
        pystac.Asset(href=f"s3://{bucket}/{href}", media_type=media_type),
    )
    return item
