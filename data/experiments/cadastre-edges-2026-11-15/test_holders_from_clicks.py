"""Tests for holders_from_clicks.is_shown. Run: python test_holders_from_clicks.py"""
import holders_from_clicks as h


def test_companies_and_cooperatives_are_shown():
    for name in ('ТОО "Тест"', 'ПК "Тест"', 'ПрК "Тест"', 'АО "Тест"'):
        assert h.is_shown(name), name


def test_unnamed_lookups_are_not_shown():
    for name in ('hidden', 'none', 'skip', ''):
        assert not h.is_shown(name), name


def test_state_offices_are_not_shown():
    for name in ('ГУ "Аппарат акима села Тест"', 'РГУ "Тест"', 'КГУ "Тест"'):
        assert not h.is_shown(name), name


def test_farms_and_partnerships_are_not_shown():
    for name in ('КХ "Тест"', 'ПТ"Тест"', 'ИП Тест'):
        assert not h.is_shown(name), name


if __name__ == '__main__':
    for k, v in sorted(globals().items()):
        if k.startswith('test_'):
            v()
            print('ok', k)
