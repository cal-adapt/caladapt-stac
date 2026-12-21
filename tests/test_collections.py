"""Tests for build_*_collection() functions — S3 and HTTP calls are mocked.

Each test verifies collection-level metadata (id, license, description,
keywords, thumbnail, providers) without touching S3 or the network.
"""

import pandas as pd
import pystac
from unittest.mock import patch, MagicMock

from scripts.constants import COLLECTION_KEYWORDS, KEYWORDS
from scripts.ingest_climate_profiles import (
    build_tmy_collection,
    build_smy_collection,
    build_xmy_persist_collection,
    build_xmy_shock_collection,
)
from scripts.ingest_hadisd import build_hadisd_collection
from scripts.ingest_hdp import build_hdp_collection
from scripts.ingest_loca2_county import build_loca2_county_collection
from scripts.ingest_loca2 import build_loca2_gridded_collection
from scripts.ingest_sea_level import build_sea_level_collection
from scripts.ingest_wrf_ucla import build_wrf_ucla_collection
from scripts.ingest_ren import build_pv_collection, build_wind_collection
from scripts.ingest_wrf_extreme_heat_tool_boundary_csv import (
    METRICS as EH_METRICS,
    VALID_BOUNDARIES as EH_VALID_BOUNDARIES,
    build_collection as build_eh_boundary_collection,
)
from scripts.ingest_wrf_hdd_cdd_tool_boundary_csv import (
    VALID_BOUNDARIES as HDD_CDD_VALID_BOUNDARIES,
    build_collection as build_hdd_cdd_boundary_collection,
)
from scripts.ingest_wrf_heat_wave_frequency_boundary_csv import (
    VALID_BOUNDARIES as HWF_VALID_BOUNDARIES,
    build_collection as build_hwf_boundary_collection,
)
from scripts.ingest_wrf_heat_wave_length_boundary_csv import (
    VALID_BOUNDARIES as HWL_VALID_BOUNDARIES,
    build_collection as build_hwl_boundary_collection,
)
from scripts.ingest_wrf_extreme_heat_season_boundary_csv import (
    VALID_BOUNDARIES as EHS_VALID_BOUNDARIES,
    build_collection as build_ehs_boundary_collection,
)

MOCK_ONE_FEATURE = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "properties": {
                "location": "test_loc",
                "station_code": "sf",
                "station_name": "San Francisco",
                "station_id": "999999-99999",
                "elevation": 5.0,
            },
            "geometry": {"type": "Point", "coordinates": [-122.4, 37.7]},
        }
    ],
}

MOCK_EMPTY_FC = {"type": "FeatureCollection", "features": []}


def _mock_response(data):
    m = MagicMock()
    m.json.return_value = data
    return m


# The values apps use to describe a collection's data form
SPATIAL_TYPES = {"grid", "point", "spatial-aggregate"}

# Where a collection's data comes from, for the STAC Browser Source filter
SOURCES = {"wrf", "loca2", "observations", "other"}


def _check_metadata(collection, expected_id, expected_license="CC-BY-4.0"):
    assert collection.id == expected_id
    assert collection.license == expected_license
    assert collection.description
    assert collection.keywords == COLLECTION_KEYWORDS[expected_id]
    assert collection.extra_fields["caladapt:spatial_type"] in SPATIAL_TYPES
    assert collection.extra_fields["caladapt:source"] in SOURCES
    assert collection.providers
    assert "thumbnail" in collection.assets


class TestCollectionKeywords:
    def test_every_collection_has_known_keywords(self):
        for collection_id, keywords in COLLECTION_KEYWORDS.items():
            assert keywords, f"{collection_id} has no keywords"
            assert set(keywords) <= set(KEYWORDS), f"{collection_id}: unknown keyword"
            assert len(keywords) == len(
                set(keywords)
            ), f"{collection_id}: duplicate keyword"

    def test_every_keyword_is_used(self):
        used = {k for keywords in COLLECTION_KEYWORDS.values() for k in keywords}
        assert used == set(KEYWORDS)


class TestBuildTmyCollection:
    @patch("scripts.ingest_climate_profiles.list_keys", return_value=[])
    @patch("scripts.ingest_climate_profiles.requests.get")
    def test_metadata(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        _check_metadata(build_tmy_collection(), "typical-met-year")

    @patch("scripts.ingest_climate_profiles.list_keys", return_value=[])
    @patch("scripts.ingest_climate_profiles.requests.get")
    def test_item_geometries_asset(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        assert "item-geometries" in build_tmy_collection().assets


class TestBuildSmyCollection:
    @patch("scripts.ingest_climate_profiles.list_keys", return_value=[])
    @patch("scripts.ingest_climate_profiles.requests.get")
    def test_metadata(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        _check_metadata(build_smy_collection(), "standard-year")


class TestBuildXmyPersistCollection:
    @patch("scripts.ingest_climate_profiles.list_keys", return_value=[])
    @patch("scripts.ingest_climate_profiles.requests.get")
    def test_metadata(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        _check_metadata(build_xmy_persist_collection(), "xmy-persist")

    @patch("scripts.ingest_climate_profiles.list_keys", return_value=[])
    @patch("scripts.ingest_climate_profiles.requests.get")
    def test_item_geometries_asset(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        assert "item-geometries" in build_xmy_persist_collection().assets


class TestBuildXmyShockCollection:
    @patch("scripts.ingest_climate_profiles.list_keys", return_value=[])
    @patch("scripts.ingest_climate_profiles.requests.get")
    def test_metadata(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        _check_metadata(build_xmy_shock_collection(), "xmy-shock")

    @patch("scripts.ingest_climate_profiles.list_keys", return_value=[])
    @patch("scripts.ingest_climate_profiles.requests.get")
    def test_item_geometries_asset(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        assert "item-geometries" in build_xmy_shock_collection().assets


class TestBuildHadisdCollection:
    @patch("scripts.ingest_hadisd.requests.get")
    def test_metadata(self, mock_get):
        mock_get.return_value = _mock_response(MOCK_ONE_FEATURE)
        col = build_hadisd_collection()
        assert col.id == "hadisd"
        assert col.license == "proprietary"
        assert col.description
        assert col.keywords == COLLECTION_KEYWORDS["hadisd"]
        assert col.extra_fields["caladapt:spatial_type"] == "point"
        assert "thumbnail" in col.assets

    @patch("scripts.ingest_hadisd.requests.get")
    def test_builds_one_item_per_feature(self, mock_get):
        mock_get.return_value = _mock_response(MOCK_ONE_FEATURE)
        items = list(build_hadisd_collection().get_items())
        assert len(items) == 1
        assert items[0].id == "hadisd-999999-99999"


class TestBuildHdpCollection:
    @patch("scripts.ingest_hdp.pd.read_csv", return_value=pd.DataFrame())
    def test_metadata(self, _):
        _check_metadata(build_hdp_collection(), "historical-data-platform")

    @patch("scripts.ingest_hdp.pd.read_csv", return_value=pd.DataFrame())
    def test_item_geometries_asset(self, _):
        assert "item-geometries" in build_hdp_collection().assets


class TestBuildLoca2CountyCollection:
    @patch("scripts.ingest_loca2_county.list_keys", return_value=[])
    @patch("scripts.ingest_loca2_county.requests.get")
    def test_metadata(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        _check_metadata(build_loca2_county_collection(), "loca2-county")

    @patch("scripts.ingest_loca2_county.list_keys", return_value=[])
    @patch("scripts.ingest_loca2_county.requests.get")
    def test_item_geometries_asset(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        assert "item-geometries" in build_loca2_county_collection().assets


class TestBuildLoca2GriddedCollection:
    @patch("scripts.ingest_loca2.list_zarr_stores", return_value=[])
    def test_metadata(self, _):
        _check_metadata(build_loca2_gridded_collection(), "loca2")


class TestBuildSeaLevelCollection:
    @patch("scripts.ingest_sea_level.list_keys", return_value=[])
    @patch("scripts.ingest_sea_level.requests.get")
    def test_metadata(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        _check_metadata(build_sea_level_collection(), "sea-level-projections")

    @patch("scripts.ingest_sea_level.list_keys", return_value=[])
    @patch("scripts.ingest_sea_level.requests.get")
    def test_item_geometries_asset(self, mock_get, _):
        mock_get.return_value = _mock_response(MOCK_EMPTY_FC)
        assert "item-geometries" in build_sea_level_collection().assets


class TestBuildWrfUclaCollection:
    @patch("scripts.ingest_wrf_ucla.list_zarr_stores", return_value=[])
    def test_metadata(self, _):
        _check_metadata(build_wrf_ucla_collection(), "wrf-ucla")

    @patch(
        "scripts.ingest_wrf_ucla.list_zarr_stores",
        return_value=[
            "wrf/ucla/miroc6/historical/day/t2/d03/",
            "wrf/ucla/miroc6/ssp370/day/t2/d03/",
            "wrf/ucla/era5/historical/day/t2/d03/",
            "wrf/ucla/era5/historical/day/etrans_sfc/d03/",
            "wrf/ucla/era5/reanalysis/day/t2/d03/",
        ],
    )
    def test_item_dates(self, _):
        dates = {
            item.id: (
                item.properties["start_datetime"][:10],
                item.properties["end_datetime"][:10],
            )
            for item in build_wrf_ucla_collection().get_items()
        }
        assert dates == {
            "wrf-ucla-miroc6-historical-day-t2-d03": ("1980-09-01", "2014-08-31"),
            "wrf-ucla-miroc6-ssp370-day-t2-d03": ("2014-09-01", "2100-08-31"),
            "wrf-ucla-era5-historical-day-t2-d03": ("1950-09-01", "2021-08-31"),
            "wrf-ucla-era5-historical-day-etrans_sfc-d03": ("1980-09-01", "2014-08-31"),
            "wrf-ucla-era5-reanalysis-day-t2-d03": ("1980-09-01", "2020-08-31"),
        }


class TestBuildPvCollection:
    @patch("scripts.ingest_ren.list_zarr_stores", return_value=[])
    def test_metadata(self, _):
        _check_metadata(build_pv_collection(), "pv-generation")


class TestBuildWindCollection:
    @patch("scripts.ingest_ren.list_zarr_stores", return_value=[])
    def test_metadata(self, _):
        _check_metadata(build_wind_collection(), "wind-generation")


class TestBuildEhBoundaryCollection:
    @patch(
        "scripts.ingest_wrf_extreme_heat_tool_boundary_csv.list_zarr_stores",
        return_value=[],
    )
    def test_metadata(self, _):
        _check_metadata(build_eh_boundary_collection(), "eh-metrics-mm-boundary-csv")

    @patch("scripts.ingest_wrf_extreme_heat_tool_boundary_csv.list_zarr_stores")
    def test_one_item_per_metric_and_boundary(self, mock_list):
        mock_list.side_effect = lambda prefix, bucket, depth: [f"{prefix}t2max_ge95F/"]
        items = list(build_eh_boundary_collection().get_items())
        assert len(items) == len(EH_METRICS) * len(EH_VALID_BOUNDARIES)
        boundaries = {item.properties["boundary"] for item in items}
        assert boundaries == set(EH_VALID_BOUNDARIES)
        for item in items:
            assert item.properties["threshold_name"] == "t2max_ge95F"
            assert item.assets["data"].href.startswith("s3://")

    @patch("scripts.ingest_wrf_extreme_heat_tool_boundary_csv.list_zarr_stores")
    def test_weighted_boundaries_use_weighted_median(self, mock_list):
        mock_list.side_effect = lambda prefix, bucket, depth: [f"{prefix}t2max_ge95F/"]
        items = list(build_eh_boundary_collection().get_items())
        for item in items:
            href = item.assets["data"].href
            boundary = item.properties["boundary"]
            if boundary in ("ca_census_tracts", "ious_pous"):
                assert f"/{boundary}/weighted_median/ssp370/" in href
            else:
                assert "weighted_median" not in href


class TestBuildHddCddBoundaryCollection:
    def test_metadata(self):
        _check_metadata(
            build_hdd_cdd_boundary_collection(), "hdd-cdd-metrics-mm-boundary-csv"
        )

    def test_one_item_per_boundary(self):
        collection = build_hdd_cdd_boundary_collection()
        items = list(collection.get_items())
        assert len(items) == len(HDD_CDD_VALID_BOUNDARIES)
        boundaries = {item.properties["boundary"] for item in items}
        assert boundaries == set(HDD_CDD_VALID_BOUNDARIES)
        assert {"ca_census_tracts", "ious_pous"} <= boundaries

    def test_weighted_boundaries_use_weighted_median(self):
        for item in build_hdd_cdd_boundary_collection().get_items():
            href = item.assets["data"].href
            boundary = item.properties["boundary"]
            if boundary in ("ca_census_tracts", "ious_pous"):
                assert f"/{boundary}/weighted_median/ssp370/" in href
            else:
                assert "weighted_median" not in href

    def test_items_have_data_asset(self):
        collection = build_hdd_cdd_boundary_collection()
        for item in collection.get_items():
            assert "data" in item.assets
            assert item.assets["data"].href.startswith("s3://")


class TestBuildHwfBoundaryCollection:
    @patch(
        "scripts.ingest_wrf_heat_wave_frequency_boundary_csv.list_zarr_stores",
        return_value=[],
    )
    def test_metadata(self, _):
        _check_metadata(build_hwf_boundary_collection(), "hwf-metrics-mm-boundary-csv")

    @patch("scripts.ingest_wrf_heat_wave_frequency_boundary_csv.list_zarr_stores")
    def test_lists_every_boundary(self, mock_list):
        mock_list.side_effect = lambda prefix, bucket, depth: [
            f"{prefix}t2max_ge95F/duration_3d/"
        ]
        items = list(build_hwf_boundary_collection().get_items())
        boundaries = {item.properties["boundary"] for item in items}
        assert boundaries == set(HWF_VALID_BOUNDARIES)
        assert {"ca_census_tracts", "ious_pous"} <= boundaries
        for item in items:
            assert "data" in item.assets
            assert item.assets["data"].href.startswith("s3://")
            weighted = item.properties["boundary"] in ("ca_census_tracts", "ious_pous")
            assert ("/weighted_median/" in item.assets["data"].href) == weighted
            assert item.properties["duration_name"] == "duration_3d"


class TestBuildHwlBoundaryCollection:
    @patch(
        "scripts.ingest_wrf_heat_wave_length_boundary_csv.list_zarr_stores",
        return_value=[],
    )
    def test_metadata(self, _):
        _check_metadata(build_hwl_boundary_collection(), "hwl-metrics-mm-boundary-csv")

    @patch("scripts.ingest_wrf_heat_wave_length_boundary_csv.list_zarr_stores")
    def test_lists_every_boundary(self, mock_list):
        mock_list.side_effect = lambda prefix, bucket, depth: [f"{prefix}t2max_ge100F/"]
        items = list(build_hwl_boundary_collection().get_items())
        boundaries = {item.properties["boundary"] for item in items}
        assert boundaries == set(HWL_VALID_BOUNDARIES)
        assert {"ca_census_tracts", "ious_pous"} <= boundaries
        for item in items:
            assert "data" in item.assets
            assert item.assets["data"].href.startswith("s3://")
            weighted = item.properties["boundary"] in ("ca_census_tracts", "ious_pous")
            assert ("/weighted_median/" in item.assets["data"].href) == weighted
            assert item.properties["threshold_name"] == "t2max_ge100F"


class TestBuildEhsBoundaryCollection:
    @patch(
        "scripts.ingest_wrf_extreme_heat_season_boundary_csv.list_zarr_stores",
        return_value=[],
    )
    def test_metadata(self, _):
        _check_metadata(build_ehs_boundary_collection(), "ehs-metrics-mm-boundary-csv")

    @patch("scripts.ingest_wrf_extreme_heat_season_boundary_csv.list_zarr_stores")
    def test_lists_every_boundary(self, mock_list):
        mock_list.side_effect = lambda prefix, bucket, depth: [f"{prefix}t2max_ge90F/"]
        items = list(build_ehs_boundary_collection().get_items())
        boundaries = {item.properties["boundary"] for item in items}
        assert boundaries == set(EHS_VALID_BOUNDARIES)
        assert {"ca_census_tracts", "ious_pous"} <= boundaries
        for item in items:
            assert "data" in item.assets
            assert item.assets["data"].href.startswith("s3://")
            weighted = item.properties["boundary"] in ("ca_census_tracts", "ious_pous")
            assert ("/weighted_median/" in item.assets["data"].href) == weighted
            assert item.properties["threshold_name"] == "t2max_ge90F"
