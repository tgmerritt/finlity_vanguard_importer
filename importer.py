"""
Vanguard CSV Importer Plugin

Imports positions from Vanguard CSV exports.
Vanguard exports have specific column names and formatting that
this plugin handles.
"""

import logging
import re
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from src.plugins.base import (
    ImporterPlugin,
    ImportResult,
)

logger = logging.getLogger(__name__)

# Vanguard-specific column mappings
VANGUARD_COLUMN_ALIASES = {
    "ticker": ["Symbol", "Ticker", "Ticker Symbol"],
    "name": [
        "Investment Name",
        "Fund Name",
        "Description",
        "Security Description",
        "Name",
        "Security Name",
    ],
    "shares": ["Shares", "Quantity", "Units", "Share Balance"],
    "price": ["Share Price", "Price", "Current Price", "NAV"],
    "market_value": [
        "Total Value",
        "Current Value",
        "Market Value",
        "Value",
        "Balance",
    ],
    "cost_basis": ["Cost Basis", "Total Cost Basis", "Cost", "Original Cost"],
    "cost_per_share": ["Average Cost", "Avg Cost", "Cost Per Share"],
    "account_number": ["Account Number", "Account #", "Acct Number"],
    "account_name": ["Account Name", "Account Type"],
}

# Symbols/entries to skip
SKIP_ENTRIES = {
    "total",
    "cash",
    "pending",
    "--",
    "n/a",
    "",
    "money market",
    "settlement fund",
    "federal money market",
    "vmfxx",  # Vanguard Federal Money Market Fund
    "vmmxx",  # Vanguard Prime Money Market Fund
}


class VanguardCSVImporter(ImporterPlugin):
    """Importer for Vanguard CSV position exports."""

    def can_handle(self, file_path: Path, content_preview: bytes) -> float:
        """
        Return confidence score for handling this file.

        Vanguard files typically have specific column names and
        may reference Vanguard in the content.
        """
        if file_path.suffix.lower() != ".csv":
            return 0.0

        try:
            preview_text = content_preview.decode("utf-8", errors="ignore")
            preview_lower = preview_text.lower()

            # Strong Vanguard indicators
            vanguard_indicators = [
                "vanguard",
                "investment name",
                "share balance",
                "fund name",
                "vfiax",  # 500 Index Admiral
                "vtsax",  # Total Stock Market Admiral
                "vbtlx",  # Total Bond Market Admiral
                "vtiax",  # Total International Admiral
                "vmfxx",  # Federal Money Market
                "voo",    # S&P 500 ETF
                "vti",    # Total Stock Market ETF
                "bnd",    # Total Bond Market ETF
            ]

            matches = sum(1 for ind in vanguard_indicators if ind in preview_lower)

            # Very high confidence if "vanguard" is mentioned
            if "vanguard" in preview_lower:
                if matches >= 3:
                    return 0.95
                return 0.85

            # Moderate confidence for Vanguard fund symbols
            if matches >= 2:
                return 0.75

            # Check for typical Vanguard column headers
            vanguard_columns = ["investment name", "share balance", "total value"]
            column_matches = sum(
                1 for col in vanguard_columns if col in preview_lower
            )
            if column_matches >= 2:
                return 0.70

            return 0.0

        except Exception:
            return 0.0

    def import_file(self, file_path: Path, account_type: str) -> ImportResult:
        """Import positions from Vanguard CSV file."""
        try:
            # Load the file
            df = self._load_vanguard_file(file_path)
            if df is None or df.empty:
                return ImportResult(
                    success=False,
                    message=f"Could not load Vanguard file: {file_path.name}",
                    errors=["File is empty or format not recognized"],
                )

            # Map columns to standard names
            column_map = self._map_columns(df)
            if "ticker" not in column_map and "name" not in column_map:
                return ImportResult(
                    success=False,
                    message="Could not find Symbol or Investment Name column",
                    errors=[f"Columns found: {list(df.columns)}"],
                )

            # Extract account name if available
            account_name = self._extract_account_name(df, column_map, file_path)

            # Process rows
            positions = []
            warnings = []

            for idx, row in df.iterrows():
                try:
                    position = self._extract_position(row, column_map)
                    if position:
                        positions.append(position)
                except Exception as e:
                    warnings.append(f"Row {idx + 1}: {str(e)}")

            if not positions:
                return ImportResult(
                    success=False,
                    message="No valid positions found in file",
                    errors=["File may be empty or contain only cash positions"],
                )

            return ImportResult(
                success=True,
                positions=positions,
                account_name=account_name,
                message=f"Imported {len(positions)} positions from Vanguard",
                warnings=warnings[:10],
            )

        except Exception as e:
            logger.exception(f"Error importing Vanguard file {file_path}: {e}")
            return ImportResult(
                success=False,
                message=f"Import failed: {str(e)}",
                errors=[str(e)],
            )

    def _load_vanguard_file(self, file_path: Path) -> Optional[pd.DataFrame]:
        """Load Vanguard CSV file, handling various formats."""
        try:
            # Try standard CSV first
            df = pd.read_csv(file_path)

            # Check if first few rows might be header/metadata
            if df.empty:
                return None

            # If the first column looks like metadata, try skipping rows
            first_col = df.columns[0]
            if "download" in str(first_col).lower() or "date" in str(first_col).lower():
                # Try skipping first row
                df = pd.read_csv(file_path, skiprows=1)

            return df

        except Exception as e:
            logger.error(f"Error loading Vanguard file {file_path}: {e}")
            # Try with different encodings
            try:
                return pd.read_csv(file_path, encoding="latin-1")
            except Exception:
                return None

    def _extract_account_name(
        self,
        df: pd.DataFrame,
        column_map: dict[str, str],
        file_path: Path,
    ) -> Optional[str]:
        """Extract account name from Vanguard file."""
        # Try to get from account columns
        account_name_col = column_map.get("account_name")
        if account_name_col and not df.empty:
            first_account = df[account_name_col].dropna().iloc[0] if len(df) > 0 else None
            if first_account:
                return f"Vanguard {first_account}"

        account_num_col = column_map.get("account_number")
        if account_num_col and not df.empty:
            first_num = df[account_num_col].dropna().iloc[0] if len(df) > 0 else None
            if first_num:
                # Mask account number for privacy
                num_str = str(first_num)
                if len(num_str) > 4:
                    return f"Vanguard ***{num_str[-4:]}"

        # Default name
        return "Vanguard Account"

    def _map_columns(self, df: pd.DataFrame) -> dict[str, str]:
        """Map Vanguard columns to standard field names."""
        column_map = {}
        df_columns = {str(col).lower().strip(): col for col in df.columns}

        for field, aliases in VANGUARD_COLUMN_ALIASES.items():
            for alias in aliases:
                alias_lower = alias.lower()
                if alias_lower in df_columns:
                    column_map[field] = df_columns[alias_lower]
                    break

        return column_map

    def _extract_position(
        self,
        row: pd.Series,
        column_map: dict[str, str],
    ) -> Optional[dict]:
        """Extract position data from a Vanguard row."""
        # Get ticker or name
        ticker_col = column_map.get("ticker")
        name_col = column_map.get("name")

        ticker = None
        name = None

        if ticker_col:
            ticker = str(row.get(ticker_col, "")).strip().upper()
        if name_col:
            name = str(row.get(name_col, "")).strip()

        # Skip if no identifiable security
        if not ticker and not name:
            return None

        # Clean up ticker
        if not ticker or ticker in ["NAN", "NONE", ""]:
            # Try to derive ticker from name for common Vanguard funds
            ticker = self._derive_ticker_from_name(name) if name else None

        if not ticker:
            ticker = "UNKNOWN"

        # Skip entries that are cash or totals
        ticker_lower = ticker.lower() if ticker else ""
        name_lower = name.lower() if name else ""

        if ticker_lower in SKIP_ENTRIES or any(
            skip in name_lower for skip in SKIP_ENTRIES
        ):
            return None

        # Get shares
        shares_col = column_map.get("shares")
        shares = self._parse_number(row.get(shares_col)) if shares_col else None

        if shares is None or shares <= 0:
            return None

        # Get price
        price_col = column_map.get("price")
        price = self._parse_number(row.get(price_col)) if price_col else None

        # Get cost basis
        cost_basis = None
        cost_basis_col = column_map.get("cost_basis")
        if cost_basis_col:
            cost_basis = self._parse_number(row.get(cost_basis_col))

        # Calculate from cost per share if needed
        if cost_basis is None:
            cost_per_share_col = column_map.get("cost_per_share")
            if cost_per_share_col:
                cost_per_share = self._parse_number(row.get(cost_per_share_col))
                if cost_per_share is not None:
                    cost_basis = cost_per_share * shares

        # All Vanguard funds are... funds (mostly)
        is_fund = self._is_fund(ticker, name or "")

        return {
            "ticker": ticker,
            "shares": shares,
            "name": name or ticker,
            "price": price,
            "cost_basis": cost_basis,
            "is_fund": is_fund,
        }

    def _derive_ticker_from_name(self, name: str) -> Optional[str]:
        """Derive ticker symbol from common Vanguard fund names."""
        name_lower = name.lower()

        # Common Vanguard funds mapping
        fund_mappings = {
            "500 index fund admiral": "VFIAX",
            "500 index fund investor": "VFINX",
            "total stock market index fund admiral": "VTSAX",
            "total stock market index fund investor": "VTSMX",
            "total bond market index fund admiral": "VBTLX",
            "total bond market index fund investor": "VBMFX",
            "total international stock index fund admiral": "VTIAX",
            "total international stock index fund investor": "VGTSX",
            "growth index fund admiral": "VIGAX",
            "value index fund admiral": "VVIAX",
            "mid-cap index fund admiral": "VIMAX",
            "small-cap index fund admiral": "VSMAX",
            "reit index fund admiral": "VGSLX",
            "target retirement": None,  # These have year-specific tickers
        }

        for pattern, ticker in fund_mappings.items():
            if pattern in name_lower and ticker:
                return ticker

        return None

    def _parse_number(self, value: Any) -> Optional[float]:
        """Parse a numeric value from Vanguard format."""
        if value is None or pd.isna(value):
            return None

        if isinstance(value, (int, float)):
            return float(value)

        try:
            cleaned = str(value).strip()
            # Remove $, commas, and whitespace
            cleaned = re.sub(r"[$,\s]", "", cleaned)

            # Handle parentheses for negative
            if cleaned.startswith("(") and cleaned.endswith(")"):
                cleaned = "-" + cleaned[1:-1]

            # Handle N/A and empty
            if cleaned.lower() in ["n/a", "--", "", "nan"]:
                return None

            return float(cleaned)

        except (ValueError, TypeError):
            return None

    def _is_fund(self, ticker: str, name: str) -> bool:
        """Determine if position is a fund/ETF."""
        ticker_upper = ticker.upper() if ticker else ""

        # Vanguard mutual funds typically end in X
        if ticker_upper.endswith("X") and len(ticker_upper) == 5:
            return True

        # Common Vanguard ETFs
        vanguard_etfs = {
            "VTI", "VOO", "VTV", "VUG", "VIG", "VYM", "VEA", "VWO",
            "VGT", "VHT", "VNQ", "BND", "BNDX", "BSV", "BIV", "BLV",
            "VXUS", "VT", "VB", "VO", "VV", "MGK", "MGV",
        }
        if ticker_upper in vanguard_etfs:
            return True

        # Check name for fund indicators
        name_lower = name.lower()
        fund_indicators = ["fund", "index", "etf", "trust", "portfolio", "admiral", "investor"]
        return any(ind in name_lower for ind in fund_indicators)

    def get_info(self) -> dict:
        """Return plugin information for display."""
        return {
            "name": self.name,
            "version": self.version,
            "type": "importer",
            "formats": [".csv"],
            "description": "Vanguard position export importer",
            "brokerage": "vanguard",
        }
