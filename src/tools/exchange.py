from typing import List
from pydantic import BaseModel, Field, ConfigDict
from fastmcp import FastMCP
from src.repos.exchange_repo import Rates


class ConversionResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    from_: str = Field(alias="from")
    to: str
    amount: float
    rate: float
    converted: float
    inferred: bool = False


class CodesOut(BaseModel):
    supported: List[str]


def register_fx(mcp: FastMCP, rates: Rates):
    """
    Registers currency exchange tools/resources.

    Tools:
      - convert_currency(from_ccy, to_ccy, amount)
      - list_currencies()

    Resources:
      - fx://rates
      - fx://exchange?from={from_ccy}&to={to_ccy}&amount={amount}
    """

    @mcp.tool
    def convert_currency(from_ccy: str, to_ccy: str, amount: float) -> ConversionResult:
        """Convert an amount FROM -> TO using pairwise CSV rates."""
        res = rates.convert(from_ccy, to_ccy, amount)
        return ConversionResult(**res)

    @mcp.tool
    def list_currencies() -> CodesOut:
        """List supported ISO 4217 currency codes."""
        return CodesOut(supported=rates.list_supported())

    @mcp.resource("fx://rates")
    def fx_rates() -> dict:
        """Supported ISO 4217 currency codes (resource)."""
        return {"supported": rates.list_supported()}

    @mcp.resource("fx://exchange?from={from_ccy}&to={to_ccy}&amount={amount}")
    def fx_exchange(from_ccy: str, to_ccy: str, amount: float) -> dict:
        """Convert currency (resource form). Usage: fx://exchange?from=USD&to=EUR&amount=100"""
        return rates.convert(from_ccy, to_ccy, amount)
