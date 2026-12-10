import pytest

from src.manager import Manager
from src.models import Parameters, Transfer


def _transfer(amount_pln: float, tenant: str = 'tenant-1') -> Transfer:
    return Transfer(
        amount_pln=amount_pln,
        date='2025-03-05',
        settlement_year=2025,
        settlement_month=3,
        tenant=tenant,
    )


@pytest.fixture
def manager() -> Manager:
    manager = Manager(Parameters())
    manager.transfers = []
    return manager


def test_no_limits_by_default_means_no_invalid_transfers(manager):
    manager.transfers = [_transfer(0.01), _transfer(1_000_000.0)]

    assert manager.min_transfer_pln is None
    assert manager.max_transfer_pln is None
    assert manager.find_invalid_transfers() == []


def test_limits_are_stored_in_manager(manager):
    manager.set_transfer_limits(100.0, 5000.0)

    assert manager.min_transfer_pln == 100.0
    assert manager.max_transfer_pln == 5000.0


def test_min_greater_than_max_is_rejected(manager):
    with pytest.raises(ValueError):
        manager.set_transfer_limits(5000.0, 100.0)


def test_transfers_below_min_and_above_max_are_reported(manager):
    too_small = _transfer(99.99)
    ok = _transfer(2500.0)
    too_big = _transfer(5000.01)
    manager.transfers = [too_small, ok, too_big]

    manager.set_transfer_limits(100.0, 5000.0)

    assert manager.find_invalid_transfers() == [too_small, too_big]


def test_boundary_values_are_valid(manager):
    manager.transfers = [_transfer(100.0), _transfer(5000.0)]

    manager.set_transfer_limits(100.0, 5000.0)

    assert manager.find_invalid_transfers() == []


def test_refunds_are_checked_by_absolute_value(manager):
    small_refund = _transfer(-50.0)
    ok_refund = _transfer(-300.0)
    huge_refund = _transfer(-9000.0)
    manager.transfers = [small_refund, ok_refund, huge_refund]

    manager.set_transfer_limits(100.0, 5000.0)

    assert manager.find_invalid_transfers() == [small_refund, huge_refund]


def test_changing_limits_changes_the_result(manager):
    transfer = _transfer(2500.0)
    manager.transfers = [transfer]

    manager.set_transfer_limits(100.0, 3000.0)
    assert manager.find_invalid_transfers() == []

    manager.set_transfer_limits(100.0, 2000.0)
    assert manager.find_invalid_transfers() == [transfer]


def test_transfers_from_data_directory():
    manager = Manager(Parameters())

    # W data/transfers.json są trzy przelewy po 2500 zł.
    manager.set_transfer_limits(100.0, 3000.0)
    assert manager.find_invalid_transfers() == []

    manager.set_transfer_limits(100.0, 2000.0)
    assert len(manager.find_invalid_transfers()) == 3
