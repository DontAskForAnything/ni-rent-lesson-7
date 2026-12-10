from src.models import Apartment, BlacklistEntry, Bill, Parameters, Tenant, TenantSettlement, Transfer, ApartmentSettlement
from typing import Dict, List, Tuple

class Manager:
    def __init__(self, parameters: Parameters):
        self.parameters = parameters 

        self.apartments = {}
        self.tenants = {}
        self.transfers = []
        self.bills = []
        self.blacklist = []
        self.min_transfer_pln = None
        self.max_transfer_pln = None
       
        self.load_data()

    def load_data(self):
        self.apartments = Apartment.from_json_file(self.parameters.apartments_json_path)
        self.tenants = Tenant.from_json_file(self.parameters.tenants_json_path)
        self.transfers = Transfer.from_json_file(self.parameters.transfers_json_path)
        self.bills = Bill.from_json_file(self.parameters.bills_json_path)
        self.blacklist = BlacklistEntry.from_json_file(self.parameters.blacklist_json_path)

    def check_tenants_apartment_keys(self) -> bool:
        for tenant in self.tenants.values():
            if tenant.apartment not in self.apartments:
                return False
        return True
    
    def get_apartment(self, apartment_key: str) -> Apartment | None:
        # Apartments are stored in a dict keyed by apartment key, so the lookup is O(1).
        return self.apartments.get(apartment_key)

    def get_apartment_costs(self, apartment_key: str, year: int = None, month: int = None) -> float | None:
        if month is not None and (month < 1 or month > 12):
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = 0.0
        for bill in self.bills:
            if bill.apartment == apartment_key and (year is None or bill.settlement_year == year) and (month is None or bill.settlement_month == month):
                total_cost += bill.amount_pln
        return total_cost

    def get_settlement(self, apartment_key: str, year: int, month: int) -> ApartmentSettlement | None:
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = self.get_apartment_costs(apartment_key, year, month)
        if total_cost is None:
            return None
        
        return ApartmentSettlement(
            key=f"{apartment_key}-{year}-{month}",
            apartment=apartment_key,
            year=year,
            month=month,
            total_due_pln=total_cost
        )
    
    def create_tenants_settlements(self, apartment_settlement: ApartmentSettlement) -> List[TenantSettlement] | None:
        if apartment_settlement.month < 1 or apartment_settlement.month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_settlement.apartment not in self.apartments:
            return None
        tenants_in_apartment = [tenant for tenant in self.tenants.values() if tenant.apartment == apartment_settlement.apartment]
        if not tenants_in_apartment:
            return []
        
        return [
            TenantSettlement(
                tenant=tenant.name,
                apartment_settlement=apartment_settlement.key,
                month=apartment_settlement.month,
                year=apartment_settlement.year,
                total_due_pln=apartment_settlement.total_due_pln / len(tenants_in_apartment)
            )
        for tenant in tenants_in_apartment ] 
    
    def get_debtors(self, apartment_key: str, year: int, month: int) -> List[str]:
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        output = []
        settlement = self.get_settlement(apartment_key, year, month)
        tenant_settlements = self.create_tenants_settlements(settlement)

        for tenant_settlement in tenant_settlements:
            tenant_transfers = [transfer for transfer in self.transfers if self.tenants[transfer.tenant].name == tenant_settlement.tenant and transfer.settlement_year == year and transfer.settlement_month == month]
            total_paid = sum([transfer.amount_pln for transfer in tenant_transfers if transfer.settlement_year == year and transfer.settlement_month == month])
            if total_paid < tenant_settlement.total_due_pln:
                output.append(tenant_settlement.tenant)
        return output
    
    def calculate_tax(self, year: int, month: int, tax_rate: float) -> float:
        total_income = sum([transfer.amount_pln for transfer in self.transfers if transfer.settlement_year == year and transfer.settlement_month == month])
        return round(total_income * tax_rate, 0)
    
    def check_deposits(self) -> float:
        total_deposits = 0.0
        total_due = 0.0
        for tenant_key, tenant in self.tenants.items():
            total_deposits += sum([transfer.amount_pln for transfer in self.transfers if self.tenants[transfer.tenant].name == tenant.name and transfer.type == 'deposit'])
            total_due += tenant.deposit_pln
        
        return total_deposits - total_due
    
    def get_annual_balance(self, year: int) -> float:
        total_income = sum([transfer.amount_pln for transfer in self.transfers if transfer.settlement_year == year])
        total_due = sum([bill.amount_pln for bill in self.bills if bill.settlement_year == year])
        return total_income - total_due
    
    def has_any_bills(self, apartment_key: str, year: int, month: int) -> bool:
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return any([bill for bill in self.bills if bill.apartment == apartment_key and bill.settlement_year == year and bill.settlement_month == month])

    @staticmethod
    def _normalize_name(full_name: str) -> str:
        """'  MAREK   Oszust ' -> 'marek oszust'"""
        return ' '.join(full_name.split()).casefold()

    def _find_blacklist_entry(self, full_name: str) -> BlacklistEntry | None:
        wanted = self._normalize_name(full_name)
        for entry in self.blacklist:
            if self._normalize_name(entry.full_name) == wanted:
                return entry
        return None

    def is_blacklisted(self, full_name: str) -> bool:
        return self._find_blacklist_entry(full_name) is not None

    def get_blacklist_reason(self, full_name: str) -> str | None:
        entry = self._find_blacklist_entry(full_name)
        return entry.reason if entry is not None else None

    def get_blacklisted_tenants(self) -> Dict[str, str]:
        """Return {tenant_key: reason} for current tenants who are on the blacklist."""
        result = {}
        for tenant_key, tenant in self.tenants.items():
            reason = self.get_blacklist_reason(tenant.name)
            if reason is not None:
                result[tenant_key] = reason
        return result

    def set_transfer_limits(self, min_pln: float, max_pln: float):
        """Set the allowed range of a transfer amount (refunds are checked by absolute value)."""
        if min_pln < 0 or max_pln < 0:
            raise ValueError("Transfer limits cannot be negative")
        if min_pln > max_pln:
            raise ValueError("Minimum transfer amount cannot be greater than maximum")
        self.min_transfer_pln = min_pln
        self.max_transfer_pln = max_pln

    def find_invalid_transfers(self) -> List[Transfer]:
        """Return transfers whose absolute amount is outside the limits set by set_transfer_limits."""
        invalid = []
        for transfer in self.transfers:
            amount = abs(transfer.amount_pln)
            if self.min_transfer_pln is not None and amount < self.min_transfer_pln:
                invalid.append(transfer)
            elif self.max_transfer_pln is not None and amount > self.max_transfer_pln:
                invalid.append(transfer)
        return invalid
