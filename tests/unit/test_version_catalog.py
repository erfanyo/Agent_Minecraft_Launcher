from launcher_app.resources.version_catalog import (
    major_version, recommended_version, version_groups,
)


def release(version, date):
    return {'id': version, 'type': 'release', 'releaseTime': date}


def test_major_version_supports_old_new_and_snapshot_names():
    assert major_version('1.21.4') == '1.21'
    assert major_version('26.2') == '26'
    assert major_version('26.3-snapshot-9') == '26'
    assert major_version('25w14a') is None


def test_weekly_snapshot_uses_the_next_release_bucket():
    snapshot = {'id': '24w01a', 'type': 'snapshot',
                'releaseTime': '2024-01-03T00:00:00+00:00'}
    manifest = {'versions': [
        release('1.21.1', '2024-08-08T00:00:00+00:00'),
        snapshot,
        release('1.20.1', '2023-06-12T00:00:00+00:00'),
    ]}
    majors, ancients, april = version_groups(manifest)
    assert majors['1.21']['snapshot'] == [snapshot]
    assert [row['id'] for row in majors['1.21']['release']] == ['1.21.1']
    assert ancients == [] and april == []


def test_ancient_and_april_fools_versions_stay_out_of_major_buckets():
    ancient = {'id': 'b1.7.3', 'type': 'old_beta',
               'releaseTime': '2011-05-31T00:00:00+00:00'}
    april = {'id': '20w14infinite', 'type': 'snapshot',
             'releaseTime': '2020-04-01T00:00:00+00:00'}
    manifest = {'versions': [
        release('1.16.5', '2021-01-15T00:00:00+00:00'), ancient, april,
    ]}
    majors, ancients, april_fools = version_groups(manifest)
    assert list(majors) == ['1.16']
    assert ancients == [ancient]
    assert april_fools == [april]


def test_recommended_version_prefers_golden_then_latest_and_handles_empty():
    releases = [release('1.21.9', '2025-08-01T00:00:00+00:00'),
                release('1.21.1', '2024-08-08T00:00:00+00:00')]
    assert recommended_version('1.21', releases) == '1.21.1'
    assert recommended_version('1.22', releases[:1]) == '1.21.9'
    assert recommended_version('1.23', []) == ''
