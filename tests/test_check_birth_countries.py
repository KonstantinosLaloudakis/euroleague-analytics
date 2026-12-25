import check_birth_countries as cb


def wiki(*countries, place='Somewhere'):
    return (place, set(countries))


def test_a_player_wikidata_puts_elsewhere_is_listed():
    out, agreed = cb.compare({'A': 'CRO', 'B': 'SRB', 'C': None}, {}, {'A': wiki('BIH'), 'B': wiki('SRB'), 'C': wiki('USA')}, {}, set())
    assert out == ['A', 'C'] and agreed == []


def test_kept_players_players_unknown_to_wikidata_and_any_of_its_countries_are_left_out():
    out, _ = cb.compare({'A': 'CRO', 'B': 'SRB', 'C': 'RUS'}, {}, {'A': wiki('BIH'), 'C': wiki('UKR', 'RUS'), 'D': wiki('USA'),
                                                                 'B': wiki()}, {}, {'A'})
    assert out == []


def test_corrections_the_league_now_agrees_with_are_listed():
    _, agreed = cb.compare({}, {'A': 'BIH', 'B': 'CRO', 'C': None}, {}, {'A': 'BIH', 'B': 'BIH', 'C': 'USA', 'D': 'USA'}, set())
    assert agreed == ['A']


def test_codes_wikidata_has_in_lower_case_are_ours():
    row = lambda code, iso: {'id': {'value': code}, 'placeLabel': {'value': 'Mostar'}, **({'iso': {'value': iso}} if iso else {})}
    assert cb.read_answer([row('bcq', 'BIH'), row('BCQ ', 'YUG'), row('000009', None)]) == {
        'BCQ': ('Mostar', {'BIH'}), '000009': ('Mostar', set())}


def test_wikidata_iso_codes_become_the_leagues():
    assert [cb.league(c) for c in ('DEU', 'GRC', 'HRV', 'SVN', 'HTI', 'TWN', 'XKX', 'XKS', 'USA', 'SRB')] == [
        'GER', 'GRE', 'CRO', 'SLO', 'HAI', 'TPE', 'KOS', 'KOS', 'USA', 'SRB']
