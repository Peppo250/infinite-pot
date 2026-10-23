"""Plain data containers for the whole simulation.

Everything a save file needs lives here. Behaviour lives in the system
modules (business.py, people.py, ...) which operate on these objects.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

SEASONS = ("Spring", "Summer", "Autumn", "Winter")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
FACETS = ("trust", "comfort", "spark", "respect")
NON_OPERATING = ("Expansion", "Fittings", "Home", "Life", "Loan", "Loan repayment", "Gifts", "Legal")


@dataclass
class Player:
    name: str = "Rin"
    look: int = 0
    pronoun: str = "they"
    cash: float = 0.0
    energy: float = 90.0
    max_energy: float = 100.0
    hearth: float = 45.0
    housing: str = "cot"
    furniture: list[str] = field(default_factory=list)
    gifts: dict[str, int] = field(default_factory=dict)
    has_ring: bool = False
    collapses: list[int] = field(default_factory=list)
    days_off: int = 0
    total_hours_worked: float = 0.0
    sick_days: int = 0                 # > 0: feverish; slower, wearier, worse soup
    sick_cause: str = ""
    decor_items: list[str] = field(default_factory=list)   # home decor you own, "fern#1"


@dataclass
class StaffMember:
    uid: str
    name: str
    look: int
    skill: float
    reliability: float
    wage: float
    trait: str
    morale: float = 70.0
    days_employed: int = 0
    present_today: bool = True
    wage_bonus: float = 0.0
    thanked_day: int = -1
    head_cook: bool = False


@dataclass
class Job:
    """A small job in the place: a spill on a table, crumbs by a seat, bowls at the counter, mud at the door."""
    uid: int
    kind: str
    anchor: str = ""          # table | seat | counter | door | bins (the renderer finds the spot)
    slot: int = 0             # which table/seat (modulo however many the place has)
    sev: float = 1.0          # grows overnight if it's left
    day: int = 0
    who: str = ""             # "" waiting, "player", a staff uid or a helper's id
    done_at: int = -1         # minute it'll be finished
    minutes: int = 0          # overrides the kind's (the closing wash-up)
    energy: float = 0.0


@dataclass
class Business:
    tier: int = 0
    reputation: float = 25.0
    price: float = 3.0
    decor: float = 100.0
    upgrades: list[str] = field(default_factory=list)
    staff: list[StaffMember] = field(default_factory=list)
    candidates: list[StaffMember] = field(default_factory=list)
    candidates_week: int = -1
    meals_total: int = 0
    regulars: float = 0.0
    golden_meals: int = 0
    mess: dict[str, float] = field(default_factory=dict)     # mess site -> 0..1 (weeds, litter, spills...)
    projects: list[str] = field(default_factory=list)        # one-off improvements done
    decor_items: list[str] = field(default_factory=list)     # decor you bought for the business, "fern#1"
    jobs: list[Job] = field(default_factory=list)            # spills, crumbs, dishes... waiting for someone
    next_job: int = 0
    last_dropin: dict[str, int] = field(default_factory=dict)  # helper -> day they last dropped by


@dataclass
class Loan:
    balance: float = 0.0
    total_borrowed: float = 0.0
    interest_paid: float = 0.0


@dataclass
class LedgerLine:
    category: str
    amount: float
    note: str = ""


@dataclass
class DayLedger:
    day: int = 1
    income: list[LedgerLine] = field(default_factory=list)
    expenses: list[LedgerLine] = field(default_factory=list)
    served: int = 0
    turned_away: int = 0
    satisfaction_sum: float = 0.0
    hours_open: float = 0.0
    hours_worked: float = 0.0
    rep_start: float = 0.0
    hearth_start: float = 0.0
    social_hearth: float = 0.0
    social_contacts: int = 0
    wet_hours: float = 0.0

    @property
    def total_income(self) -> float:
        return round(sum(l.amount for l in self.income), 2)

    @property
    def total_expenses(self) -> float:
        return round(sum(l.amount for l in self.expenses), 2)

    @property
    def net(self) -> float:
        return round(self.total_income - self.total_expenses, 2)

    @property
    def operating_net(self) -> float:
        """Profit from running the business, ignoring purchases and borrowing."""
        inc = sum(l.amount for l in self.income if l.category not in NON_OPERATING)
        exp = sum(l.amount for l in self.expenses if l.category not in NON_OPERATING)
        return round(inc - exp, 2)

    @property
    def avg_satisfaction(self) -> float:
        return self.satisfaction_sum / self.served if self.served else 0.0


@dataclass
class Memory:
    day: int
    text: str
    feeling: str  # joy, warm, proud, hurt, sad, angry, amused, tender
    weight: float = 1.0
    key: str = ""


@dataclass
class Bond:
    cid: str
    met: bool = False
    trust: float = 0.0
    comfort: float = 0.0
    spark: float = 0.0
    respect: float = 0.0
    friendship: float = 0.0
    stage: str = "Stranger"
    mood: str = "Content"
    last_talk_day: int = -99
    talks_today: int = 0
    gift_day: int = -99
    drink_day: int = -99
    last_contact_day: int = -99
    memories: list[Memory] = field(default_factory=list)
    events_done: list[str] = field(default_factory=list)
    topics_seen: list[str] = field(default_factory=list)
    partner_since: int = -1
    married_day: int = -1
    hurt: float = 0.0
    helping_days: list[str] = field(default_factory=list)
    gained_today: float = 0.0
    gained_day: int = -1
    date_day: int = -99


@dataclass
class Appointment:
    cid: str
    day: int
    hour: float
    location: str
    kind: str = "date"
    note: str = ""
    status: str = "pending"  # pending, kept, missed, cancelled


@dataclass
class Promise:
    cid: str
    key: str
    text: str
    due_day: int
    status: str = "pending"


@dataclass
class RivalState:
    active: bool = False
    arrived_day: int = -1
    next_move_day: int = -1
    move: str = ""
    move_days_left: int = 0
    renovation_drain: float = 0.0
    counter_today: bool = False
    respect: float = 0.0
    cookoff_day: int = -1
    cookoff_result: str = ""  # "", "won", "lost"
    resolved: bool = False
    history: list[str] = field(default_factory=list)


@dataclass
class World:
    day: int = 1
    minute: int = 360  # minutes since midnight of the current day (may exceed 1440 after midnight)
    weather: str = "Clear"
    tomorrow_weather: str = "Clear"
    climate: str = "Steady Times"
    climate_days_left: int = 7
    location: str = "home"
    phase: str = "morning"  # morning, service, free, ended
    open_hour: float = 8.0
    close_hour: float = 17.0
    seed: int = 0


@dataclass
class Stats:
    total_income: float = 0.0
    total_expenses: float = 0.0
    best_day: float = 0.0
    profit_streak: int = 0
    days_since_social: int = 0
    dates: int = 0
    gifts_given: int = 0
    promises_kept: int = 0
    promises_broken: int = 0
    kids_fed: int = 0
    events_seen: list[str] = field(default_factory=list)
    net_history: list[float] = field(default_factory=list)
    hearth_history: list[float] = field(default_factory=list)
    rep_history: list[float] = field(default_factory=list)
    cash_history: list[float] = field(default_factory=list)


@dataclass
class GameState:
    version: int = 4
    player: Player = field(default_factory=Player)
    business: Business = field(default_factory=Business)
    loan: Loan = field(default_factory=Loan)
    world: World = field(default_factory=World)
    rival: RivalState = field(default_factory=RivalState)
    bonds: dict[str, Bond] = field(default_factory=dict)
    appointments: list[Appointment] = field(default_factory=list)
    promises: list[Promise] = field(default_factory=list)
    flags: dict[str, int] = field(default_factory=dict)
    ledger: DayLedger = field(default_factory=DayLedger)
    last_ledger: Optional[DayLedger] = None
    stats: Stats = field(default_factory=Stats)
    journal: list[str] = field(default_factory=list)
    dating_banned: bool = False
    ending: str = ""
    rng_state: list = field(default_factory=list)
    layouts: dict[str, dict[str, list[float]]] = field(default_factory=dict)  # scene -> furniture key -> [x, z, turns]
