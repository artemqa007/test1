"""
Constant Product AMM (x * y = k) simulation.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Pool:
    token_a: str
    token_b: str
    reserve_a: float
    reserve_b: float
    fee_bps: int = 30  # 0.30% fee

    lp_shares: float = field(init=False)

    def __post_init__(self):
        self.lp_shares = (self.reserve_a * self.reserve_b) ** 0.5

    @property
    def k(self) -> float:
        return self.reserve_a * self.reserve_b

    @property
    def price_a_in_b(self) -> float:
        """Price of token A denominated in token B."""
        return self.reserve_b / self.reserve_a

    @property
    def price_b_in_a(self) -> float:
        """Price of token B denominated in token A."""
        return self.reserve_a / self.reserve_b

    def _fee_multiplier(self) -> float:
        return 1 - self.fee_bps / 10_000

    def quote_a_to_b(self, amount_in: float) -> float:
        """Return amount of B received for `amount_in` of A (excluding fee)."""
        if amount_in <= 0:
            raise ValueError("amount_in must be positive")
        amount_in_with_fee = amount_in * self._fee_multiplier()
        return (self.reserve_b * amount_in_with_fee) / (self.reserve_a + amount_in_with_fee)

    def quote_b_to_a(self, amount_in: float) -> float:
        """Return amount of A received for `amount_in` of B (excluding fee)."""
        if amount_in <= 0:
            raise ValueError("amount_in must be positive")
        amount_in_with_fee = amount_in * self._fee_multiplier()
        return (self.reserve_a * amount_in_with_fee) / (self.reserve_b + amount_in_with_fee)

    def swap_a_to_b(self, amount_in: float) -> float:
        """Execute swap: deposit `amount_in` A, receive B. Returns amount out."""
        amount_out = self.quote_a_to_b(amount_in)
        self.reserve_a += amount_in
        self.reserve_b -= amount_out
        return amount_out

    def swap_b_to_a(self, amount_in: float) -> float:
        """Execute swap: deposit `amount_in` B, receive A. Returns amount out."""
        amount_out = self.quote_b_to_a(amount_in)
        self.reserve_b += amount_in
        self.reserve_a -= amount_out
        return amount_out

    def add_liquidity(self, amount_a: float, max_amount_b: Optional[float] = None) -> float:
        """
        Add liquidity proportional to current reserves.
        Returns LP shares minted.
        """
        if amount_a <= 0:
            raise ValueError("amount_a must be positive")
        ratio = self.reserve_b / self.reserve_a
        amount_b = amount_a * ratio
        if max_amount_b is not None and amount_b > max_amount_b:
            raise ValueError(
                f"Required {amount_b:.6f} {self.token_b} but max_amount_b={max_amount_b:.6f}"
            )
        shares = self.lp_shares * (amount_a / self.reserve_a)
        self.reserve_a += amount_a
        self.reserve_b += amount_b
        self.lp_shares += shares
        return shares

    def remove_liquidity(self, shares: float) -> tuple[float, float]:
        """
        Burn `shares` of LP tokens.
        Returns (amount_a, amount_b) withdrawn.
        """
        if shares <= 0 or shares > self.lp_shares:
            raise ValueError("Invalid share amount")
        fraction = shares / self.lp_shares
        amount_a = self.reserve_a * fraction
        amount_b = self.reserve_b * fraction
        self.reserve_a -= amount_a
        self.reserve_b -= amount_b
        self.lp_shares -= shares
        return amount_a, amount_b

    def price_impact(self, amount_in: float, a_to_b: bool = True) -> float:
        """Return price impact as a fraction (0.01 = 1%)."""
        mid_price = self.price_a_in_b if a_to_b else self.price_b_in_a
        if a_to_b:
            amount_out = self.quote_a_to_b(amount_in)
            exec_price = amount_out / amount_in
        else:
            amount_out = self.quote_b_to_a(amount_in)
            exec_price = amount_out / amount_in
        return abs(exec_price - mid_price) / mid_price

    def __repr__(self) -> str:
        return (
            f"Pool({self.token_a}/{self.token_b} "
            f"reserves={self.reserve_a:.4f}/{self.reserve_b:.4f} "
            f"price={self.price_a_in_b:.6f} "
            f"k={self.k:.2f})"
        )


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pool = Pool(token_a="ETH", token_b="USDC", reserve_a=100.0, reserve_b=200_000.0)
    print("=== Initial state ===")
    print(pool)
    print(f"ETH price: ${pool.price_a_in_b:,.2f} USDC")

    print("\n=== Swap 1 ETH → USDC ===")
    usdc_out = pool.swap_a_to_b(1.0)
    print(f"Received: {usdc_out:.2f} USDC")
    print(pool)

    print("\n=== Swap 2000 USDC → ETH ===")
    eth_out = pool.swap_b_to_a(2_000.0)
    print(f"Received: {eth_out:.6f} ETH")
    print(pool)

    print("\n=== Add liquidity (5 ETH) ===")
    shares = pool.add_liquidity(5.0)
    print(f"LP shares minted: {shares:.4f}")
    print(pool)

    print("\n=== Remove liquidity (half shares) ===")
    a_out, b_out = pool.remove_liquidity(shares / 2)
    print(f"Withdrawn: {a_out:.6f} ETH, {b_out:.2f} USDC")
    print(pool)

    print("\n=== Price impact for large swap (10 ETH) ===")
    impact = pool.price_impact(10.0, a_to_b=True)
    print(f"Price impact: {impact * 100:.4f}%")
