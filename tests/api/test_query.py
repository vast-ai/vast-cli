"""Tests for vastai/api/query.py — parse_query, field definitions, numeric_version."""

import os
import time

import pytest
from vastai.api.query import (
    parse_query, numeric_version, string_to_unix_epoch, fix_date_fields,
    offers_fields, offers_alias, offers_mult,
    benchmarks_fields, templates_fields, invoices_fields,
)
from vastai.utils import preprocess_search_query


@pytest.fixture
def tz_los_angeles(monkeypatch):
    """Force the process timezone to UTC-7/-8 so local/UTC drift shows up."""
    if not hasattr(time, "tzset"):
        pytest.skip("tzset unavailable on this platform")
    monkeypatch.setenv("TZ", "America/Los_Angeles")
    time.tzset()
    yield
    time.tzset()


class TestNumericVersion:
    def test_standard(self):
        assert numeric_version("1.2.3") == 1002003

    def test_zero_padded(self):
        assert numeric_version("12.0.1") == 12000001

    def test_large(self):
        assert numeric_version("535.129.3") == 535129003

    def test_invalid_returns_none(self, capsys):
        result = numeric_version("bad")
        assert result is None


class TestStringToUnixEpoch:
    def test_none_returns_none(self):
        assert string_to_unix_epoch(None) is None

    def test_float_string(self):
        assert string_to_unix_epoch("1700000000.0") == 1700000000.0

    def test_date_string(self):
        result = string_to_unix_epoch("01/15/2024")
        assert isinstance(result, float)
        assert result > 0

    def test_date_string_is_utc_midnight(self):
        # 2024-01-15 00:00:00 UTC = 1705276800
        assert string_to_unix_epoch("01/15/2024") == 1705276800.0

    def test_date_string_unaffected_by_local_timezone(self, tz_los_angeles):
        # Under PST the old time.mktime(dt.timetuple()) implementation produced
        # 1705305600 (2024-01-15 00:00 PST = 08:00 UTC). Must now match UTC.
        assert string_to_unix_epoch("01/15/2024") == 1705276800.0


class TestFixDateFields:
    def test_converts_date_fields(self):
        query = {"when": {"gte": "1700000000"}, "name": {"eq": "test"}}
        result = fix_date_fields(query, ["when"])
        assert result["when"]["gte"] == 1700000000.0
        assert result["name"]["eq"] == "test"

    def test_leaves_non_date_fields(self):
        query = {"score": {"gt": "5"}}
        result = fix_date_fields(query, ["when"])
        assert result["score"]["gt"] == "5"


class TestParseQuery:
    def test_equality(self):
        result = parse_query("num_gpus=1", fields=offers_fields)
        assert result["num_gpus"]["eq"] == "1"

    def test_double_equals(self):
        result = parse_query("num_gpus==1", fields=offers_fields)
        assert result["num_gpus"]["eq"] == "1"

    def test_gt(self):
        result = parse_query("reliability>0.98", fields=offers_fields)
        assert result["reliability"]["gt"] == "0.98"

    def test_gte(self):
        result = parse_query("reliability>=0.98", fields=offers_fields)
        assert result["reliability"]["gte"] == "0.98"

    def test_lt(self):
        result = parse_query("dph_total<1.0", fields=offers_fields)
        assert result["dph_total"]["lt"] == "1.0"

    def test_lte(self):
        result = parse_query("dph_total<=1.0", fields=offers_fields)
        assert result["dph_total"]["lte"] == "1.0"

    def test_neq(self):
        result = parse_query("gpu_name!=RTX_3090", fields=offers_fields)
        assert result["gpu_name"]["neq"] == "RTX 3090"

    def test_boolean_true(self):
        result = parse_query("rentable=true", fields=offers_fields)
        assert result["rentable"]["eq"] is True

    def test_boolean_false(self):
        result = parse_query("rented=false", fields=offers_fields)
        assert result["rented"]["eq"] is False

    def test_null_value(self):
        result = parse_query("external=None", fields=offers_fields)
        assert result["external"]["eq"] is None

    def test_wildcard_any_deletes_field(self):
        result = parse_query("gpu_name=any", res={"gpu_name": {"eq": "RTX_3090"}}, fields=offers_fields)
        assert "gpu_name" not in result

    def test_wildcard_star(self):
        result = parse_query("gpu_name=*", res={"gpu_name": {"eq": "RTX_3090"}}, fields=offers_fields)
        assert "gpu_name" not in result

    def test_field_alias(self):
        result = parse_query("cuda_vers>=12.0", fields=offers_fields, field_alias=offers_alias)
        assert "cuda_max_good" in result

    def test_field_alias_preserves_prior_constraint(self):
        """Aliased fields used alongside a prior constraint on the canonical name
        (or on a prior use of the same alias) must not drop the existing op."""
        # Pre-seed a constraint on the alias; parsing another op on the same alias
        # must merge, not clobber.
        result = parse_query(
            "cuda_vers>=12.0 cuda_vers<14.0",
            fields=offers_fields, field_alias=offers_alias,
        )
        assert result["cuda_max_good"]["gte"] == "12.0"
        assert result["cuda_max_good"]["lt"] == "14.0"

    def test_field_multiplier(self):
        result = parse_query("cpu_ram>=16", fields=offers_fields, field_multiplier=offers_mult)
        assert result["cpu_ram"]["gte"] == 16000.0

    def test_duration_multiplier(self):
        result = parse_query("duration>=1", fields=offers_fields, field_multiplier=offers_mult)
        assert result["duration"]["gte"] == 86400.0

    def test_list_input(self):
        result = parse_query(["num_gpus=1", "gpu_name=RTX_3090"], fields=offers_fields)
        assert "num_gpus" in result
        assert "gpu_name" in result

    def test_res_accumulation(self):
        res = {"verified": {"eq": True}}
        result = parse_query("num_gpus=1", res=res, fields=offers_fields)
        assert result["verified"]["eq"] is True
        assert result["num_gpus"]["eq"] == "1"

    def test_unconsumed_text_raises(self):
        with pytest.raises(ValueError, match="Unconsumed"):
            parse_query("bad query ^^^ stuff", fields=offers_fields)

    def test_driver_version_converted(self):
        result = parse_query("driver_version>=535.129.3", fields=offers_fields)
        assert result["driver_version"]["gte"] == 535129003

    def test_quoted_string(self):
        result = parse_query('gpu_name="RTX 4090"', fields=offers_fields)
        assert result["gpu_name"]["eq"] == "RTX 4090"

    def test_none_returns_res(self):
        res = {"x": {"eq": 1}}
        assert parse_query(None, res=res) is res

    def test_empty_string(self):
        result = parse_query("", fields=offers_fields)
        assert result == {}

    def test_underscore_replaced_with_space_in_value(self):
        result = parse_query("gpu_name=RTX_4090", fields=offers_fields)
        assert result["gpu_name"]["eq"] == "RTX 4090"


class TestPreprocessSearchQueryKeepsEveryTerm:
    """``preprocess_search_query`` rebuilds the query from its own parse, so a
    value form its grammar cannot read is not reported as an error -- the term
    silently disappears, and so does every term after it. Every value form
    ``parse_query`` accepts has to survive it.

    Only a query carrying ``georegion=true`` or ``chunked=true`` is rebuilt at
    all, so every case here carries one.
    """

    # The query shape SkyPilot's Vast provisioner sends. The quoted geolocation
    # is the third term, so this used to preprocess to '' -- a search with no
    # filters at all.
    SKYPILOT_QUERY = ('chunked=true georegion=true geolocation="AS" '
                      'disk_space>=40 num_gpus=1 gpu_name="L40S" '
                      'cpu_ram>="64.0"')

    def test_quoted_value_does_not_truncate_the_query(self):
        geo, chunked, q = preprocess_search_query(self.SKYPILOT_QUERY)
        assert geo is True
        assert chunked is True
        assert 'geolocation in [' in q and 'JP' in q
        for term in ('disk_space >= 40', 'num_gpus = 1',
                     'gpu_name = "L40S"', 'cpu_ram >= "64.0"'):
            assert term in q

    def test_quoted_value_containing_a_space_survives(self):
        _geo, _chunked, q = preprocess_search_query(
            'chunked = true gpu_name = "RTX 4090" num_gpus = 1')
        assert 'gpu_name = "RTX 4090"' in q
        assert 'num_gpus = 1' in q

    def test_single_quoted_value_survives(self):
        _geo, _chunked, q = preprocess_search_query(
            "chunked = true gpu_name = 'RTX 4090' num_gpus = 1")
        assert "gpu_name = 'RTX 4090'" in q
        assert 'num_gpus = 1' in q

    def test_decimal_value_keeps_its_fraction(self):
        _geo, _chunked, q = preprocess_search_query(
            'chunked = true duration > 2.5 num_gpus = 1')
        assert 'duration > 2.5' in q

    def test_decimal_value_does_not_swallow_later_terms(self):
        """A decimal used to match only its integer part, then stop the parse."""
        _geo, _chunked, q = preprocess_search_query(
            'chunked = true reliability > 0.99 num_gpus = 1')
        assert 'reliability > 0.99' in q
        assert 'num_gpus = 1' in q

    def test_bracketed_list_survives(self):
        _geo, _chunked, q = preprocess_search_query(
            'chunked = true geolocation in [JP,TW] num_gpus = 1')
        assert 'geolocation in [JP,TW]' in q
        assert 'num_gpus = 1' in q

    def test_value_with_several_dots_survives(self):
        _geo, _chunked, q = preprocess_search_query(
            'chunked = true driver_version >= 535.104.05 num_gpus = 1')
        assert 'driver_version >= 535.104.05' in q
        assert 'num_gpus = 1' in q

    def test_quoted_region_code_is_expanded(self):
        """The region code is compared unquoted, so a quoted one still expands."""
        geo, _chunked, q = preprocess_search_query(
            'geolocation = "NA" georegion = true')
        assert geo is True
        assert 'geolocation in [CA,US]' in q

    def test_unparsable_query_is_returned_untouched(self):
        """What cannot be read in full is never rebuilt from a partial parse."""
        query = 'chunked = true num_gpus'
        assert preprocess_search_query(query) == (False, False, query)

    def test_unparsable_query_warns(self, capsys):
        """Passing it through changes what the search does -- the directives
        stay in the query as if they were fields and nothing is expanded -- so
        it cannot be silent."""
        preprocess_search_query('chunked = true num_gpus')
        assert 'Warning' in capsys.readouterr().err

    def test_quoted_directive_is_recognised(self):
        """A directive is compared unquoted, the same as a region code."""
        _geo, chunked, q = preprocess_search_query('chunked="true" num_gpus=1')
        assert chunked is True
        assert 'chunked' not in q
        assert 'num_gpus = 1' in q

    def test_every_filter_reaches_the_parsed_query(self):
        """End to end: preprocess -> parse_query. Before the fix this produced
        an empty dict, so search_offers ran with no filters."""
        _geo, _chunked, query_str = preprocess_search_query(
            self.SKYPILOT_QUERY + ' duration>2.5')
        query = parse_query(query_str, {}, offers_fields, offers_alias,
                            offers_mult)
        assert 'JP' in query['geolocation']['in']
        assert query['disk_space'] == {'gte': '40'}
        assert query['num_gpus'] == {'eq': '1'}
        assert query['gpu_name'] == {'eq': 'L40S'}   # quotes stripped downstream
        assert query['cpu_ram'] == {'gte': 64.0 * 1000}
        assert query['duration'] == {'gt': 2.5 * 24 * 60 * 60}


class TestFieldSets:
    def test_offers_fields_not_empty(self):
        assert len(offers_fields) > 0

    def test_offers_fields_has_expected(self):
        assert "gpu_name" in offers_fields
        assert "num_gpus" in offers_fields
        assert "dph_total" in offers_fields

    def test_benchmarks_fields_not_empty(self):
        assert len(benchmarks_fields) > 0
        assert "value" in benchmarks_fields
        assert "template_hash" in benchmarks_fields
        # AUTO-1418 renamed these away; they must not linger as real columns.
        assert "score" not in benchmarks_fields
        assert "name" not in benchmarks_fields

    def test_benchmarks_fields_omit_what_the_api_does_not_return(self):
        for field in ("launch_args", "details", "contract_id", "image"):
            assert field not in benchmarks_fields

    def test_templates_fields_not_empty(self):
        assert len(templates_fields) > 0
        assert "image" in templates_fields

    def test_invoices_fields_not_empty(self):
        assert len(invoices_fields) > 0
        assert "amount_cents" in invoices_fields

    def test_offers_alias_maps_correctly(self):
        assert offers_alias["cuda_vers"] == "cuda_max_good"
        assert offers_alias["dph"] == "dph_total"

    def test_offers_mult_values(self):
        assert offers_mult["cpu_ram"] == 1000
        assert offers_mult["duration"] == 86400.0
