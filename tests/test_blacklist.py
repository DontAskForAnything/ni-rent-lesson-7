"""Testy funkcjonalne: czarna lista najemców (zadanie B).

Wymagania dla osoby implementującej:

* Plik ``data/blacklist.json`` zawiera listę obiektów z polami
  ``first_name``, ``last_name`` i ``reason`` (imię, nazwisko, powód wpisu).
* Ścieżka do pliku to ``Parameters.blacklist_json_path``
  (domyślnie ``'data/blacklist.json'``).
* Model danych ``BlacklistEntry`` w ``src/models.py`` wczytuje plik metodą
  statyczną ``from_json_file(path)``, tak jak pozostałe modele.
* ``Manager`` po utworzeniu ma listę wpisów w atrybucie ``blacklist``.
* ``Manager.is_blacklisted(full_name)`` mówi, czy osoba o podanym imieniu
  i nazwisku jest na liście. Wielkość liter i nadmiarowe spacje nie mają
  znaczenia.
* ``Manager.get_blacklist_reason(full_name)`` zwraca powód wpisu albo ``None``.
* ``Manager.get_blacklisted_tenants()`` zwraca słownik
  ``{klucz_najemcy: powód}`` dla obecnych najemców, którzy są na liście.
"""
import json

import pytest

from src.manager import Manager
from src.models import BlacklistEntry, Parameters


BLACKLIST = [
    {'first_name': 'Marek', 'last_name': 'Oszust', 'reason': 'Zaległości w czynszu za 6 miesięcy'},
    {'first_name': 'Adam', 'last_name': 'Kowalski', 'reason': 'Zniszczenie mieszkania'},
]


@pytest.fixture
def blacklist_path(tmp_path):
    def _write(entries: list) -> str:
        path = tmp_path / 'blacklist.json'
        path.write_text(json.dumps(entries, ensure_ascii=False), encoding='utf-8')
        return str(path)
    return _write


@pytest.fixture
def manager(blacklist_path) -> Manager:
    """Manager z danymi z katalogu data/ i czarną listą z pliku tymczasowego."""
    return Manager(Parameters(blacklist_json_path=blacklist_path(BLACKLIST)))


def test_blacklist_entry_is_loaded_from_json_file(blacklist_path):
    entries = BlacklistEntry.from_json_file(blacklist_path(BLACKLIST))

    assert len(entries) == 2
    assert all(isinstance(entry, BlacklistEntry) for entry in entries)
    assert entries[0].first_name == 'Marek'
    assert entries[0].last_name == 'Oszust'
    assert entries[0].reason == 'Zaległości w czynszu za 6 miesięcy'


def test_manager_loads_blacklist_from_data_directory_by_default():
    manager = Manager(Parameters())

    assert Parameters().blacklist_json_path == 'data/blacklist.json'
    assert isinstance(manager.blacklist, list)
    assert len(manager.blacklist) > 0
    assert all(isinstance(entry, BlacklistEntry) for entry in manager.blacklist)


def test_person_on_blacklist_is_rejected_with_reason(manager):
    assert manager.is_blacklisted('Marek Oszust') is True
    assert manager.get_blacklist_reason('Marek Oszust') == 'Zaległości w czynszu za 6 miesięcy'


def test_person_not_on_blacklist_is_accepted(manager):
    assert manager.is_blacklisted('Ewa Adamska') is False
    assert manager.get_blacklist_reason('Ewa Adamska') is None


def test_matching_ignores_letter_case_and_extra_spaces(manager):
    assert manager.is_blacklisted('marek oszust') is True
    assert manager.is_blacklisted('  MAREK   Oszust ') is True


def test_only_full_name_matches(manager):
    assert manager.is_blacklisted('Marek') is False
    assert manager.is_blacklisted('Oszust') is False
    assert manager.is_blacklisted('Marek Nowak') is False
    assert manager.is_blacklisted('') is False


def test_current_tenants_on_blacklist_are_reported(manager):
    # Adam Kowalski (tenant-2) mieszka w apart-polanka i jest na liście z pliku tymczasowego.
    assert manager.get_blacklisted_tenants() == {'tenant-2': 'Zniszczenie mieszkania'}


def test_empty_blacklist_rejects_nobody(blacklist_path):
    manager = Manager(Parameters(blacklist_json_path=blacklist_path([])))

    assert manager.blacklist == []
    assert manager.is_blacklisted('Marek Oszust') is False
    assert manager.get_blacklisted_tenants() == {}


def test_nobody_living_in_apartments_is_on_the_blacklist_in_data_directory():
    manager = Manager(Parameters())

    assert manager.get_blacklisted_tenants() == {}
