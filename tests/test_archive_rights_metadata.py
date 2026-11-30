from history_of_countries.open_footage import archive_rights

def test_archive_accepts_explicit_public_domain_and_attribution_metadata_without_url():
    assert archive_rights({"usage":"Public Domain"})["license"]=="Public domain"
    record=archive_rights({"rights":"CC BY 4.0"})
    assert record["license"]=="CC BY 4.0" and record["rights_evidence"]["field"]=="rights"
    assert archive_rights({"license":"CC0"})["license"]=="CC0"

def test_public_access_is_not_a_rights_declaration_and_restricted_terms_do_not_pass():
    for metadata in ({"access-restricted-item":"false"},{"creator":"National Archives"},
                     {"rights":"not public domain"},{"rights":"public domain status unknown"},
                     {"rights":"CC BY-NC 4.0"},{"rights":"CC BY-SA 4.0"}):
        assert archive_rights(metadata) is None
