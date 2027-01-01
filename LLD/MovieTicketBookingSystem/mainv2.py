"""
LLD / Machine Coding: Movie Ticket Booking System (BookMyShow)

Design and implement an object-oriented, thread-safe Movie Ticket Booking System (BookMyShow)
that supports browsing movies/shows across theaters and screens, viewing seat availability,
temporarily holding seats with a timeout/TTL during checkout, confirming bookings after payment,
and automatically releasing expired or failed holds.

Ensure two concurrent users cannot double-book the same seat for the same show, and structure
your classes cleanly so pricing/payment strategies and seat types can be extended easily.
"""

# Enums = PaymentStatus, SeatStatus, Language, Genre
# Entities = User, Movie, Seat, Show, Screen, CinemaHall, PaymentReceipt
# Strategy Pattern = PayStrategy
# Facade Pattern = SeatBookingService
import threading
import time
import uuid
from enum import Enum, auto
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Optional

class Langauge(Enum):
    ENGLISH = auto()
    HINDI = auto()
    MALAYALAM = auto()

class Genre(Enum):
    COMEDY = auto()
    THRILLER = auto()
    DRAMA = auto()

class PaymentStatus(Enum):
    SUCCESS = auto()
    FAILURE = auto()

class SeatStatus(Enum):
    AVAILABLE = auto()
    HOLD = auto()
    BOOKED = auto()

@dataclass
class Movie:
    name: str
    language: Langauge
    genre: Genre
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

@dataclass
class User:
    name: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

@dataclass
class Seat:
    id: int
    amount: float
    locked_by: Optional[User] = None
    expires_at: float = 0.
    status: SeatStatus = SeatStatus.AVAILABLE
    _lock: threading.RLock = field(default_factory=threading.RLock)

    def is_available(self) -> bool:
        with self._lock:
            return self.status == SeatStatus.AVAILABLE or (self.status == SeatStatus.HOLD and self.expires_at <= time.time())

    def hold_seat(self, user: User):
        with self._lock:
            if not self.is_available():
                raise ValueError("Seat is not available")
            self.locked_by = user
            self.expires_at = time.time() + 2.0
            self.status = SeatStatus.HOLD

    def book_seat(self, user: User):
        with self._lock:
            if self.status != SeatStatus.HOLD:
                raise ValueError("Seat is not on hold for booking")

            if self.locked_by.id != user.id:
                raise ValueError("Booking request not from same user who currently holds the lock")

            if self.expires_at > time.time():
                self.status = SeatStatus.BOOKED
                print(f"Seat:{self.id} successfully booked")
            else:
                self.expires_at = 0.
                self.locked_by = None
                self.status = SeatStatus.AVAILABLE
                print(f"Seat: {self.id} is made available because hold expired")
                self.hold_seat(user)
                self.status = SeatStatus.BOOKED
                print(f"Seat: {self.id} is booked")

    def release_seat(self):
        with self._lock:
            if self.status != SeatStatus.BOOKED:
                raise ValueError("Requested Seat is not booked")

            self.locked_by = None
            self.expires_at = 0.
            self.status = SeatStatus.AVAILABLE
            print(f"Seat: {self.id} is made available")



@dataclass
class Show:
    id: int
    seat_ids: List[int]
    movie: Movie

@dataclass
class Screen:
    id: int
    show_ids: List[int]

@dataclass
class CinemaHall:
    id: int
    screen_ids: List[int]

@dataclass
class PaymentReceipt:
    amount: float
    status: PaymentStatus = PaymentStatus.SUCCESS
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

class PayStrategy(ABC):
    @abstractmethod
    def pay(self, amount) -> PaymentReceipt:
        pass

    @abstractmethod
    def refund(self, amount) -> PaymentReceipt:
        pass

@dataclass
class UPIPayStrategy(PayStrategy):
    simulate_failure: bool = False

    def pay(self, amount) -> PaymentReceipt:
        print("[PG] init payment")
        receipt = PaymentReceipt(amount)
        if self.simulate_failure:
            receipt.status = PaymentStatus.FAILURE
            print(f"[PG] Payment of amount: {amount} is unsuccessful")
        else:
            print(f"[PG] Payment of amount: {amount} is successful")
        return receipt

    def refund(self, amount) -> PaymentReceipt:
        print("[PG] init refund")
        receipt = PaymentReceipt(amount)
        if self.simulate_failure:
            receipt.status = PaymentStatus.FAILURE
            print(f"[PG] Refund of amount: {amount} is unsuccessful")
        else:
            print(f"[PG] Refund of amount: {amount} is successful")
        return receipt

class SeatBookingService:
    def __init__(self, seat_amount_map: Dict[int, float], pay_strategy: PayStrategy):
        self.seats = [Seat(i, amt) for i, amt in seat_amount_map.items()]
        self.seat_map = {seat.id: seat for seat in self.seats}
        self.pay_strategy = pay_strategy

    def book_seat(self, user: User, seat_no: int):
        if seat_no not in self.seat_map:
            raise ValueError(f"Seat no:{seat_no} not in seat map")
        seat = self.seat_map[seat_no]

        if not seat.is_available():
            raise ValueError(f"Requested seat is not available")

        seat.hold_seat(user)
        receipt = self.pay_strategy.pay(seat.amount)
        print(f"receipt: {receipt}")
        if receipt.status == PaymentStatus.SUCCESS:
            print("[Service] Payment successful. Proceeding to seat booking")
            seat.book_seat(user)
        else:
            print("[Service] Payment failed. Releasing seat back")
            seat.release_seat()

    def release_seat(self, seat_no: int):
        if seat_no not in self.seat_map:
            raise ValueError(f"Seat no:{seat_no} not in seat map")
        seat = self.seat_map[seat_no]

        seat.release_seat()
        refund_receipt = self.pay_strategy.refund(seat.amount)
        print(f"Refund receipt: {refund_receipt}")



if __name__ == '__main__':
    user1 = User(name="Ravi")
    seat_amount_map = {
        1: 20.0,
        2: 30.0,
        3: 50.0
    }
    movie = Movie(name="Ramayana", language=Langauge.HINDI, genre=Genre.DRAMA)
    show = Show(id=1, seat_ids=[1,2,3], movie=movie)
    screen = Screen(id=1, show_ids=[1])
    cinemaHall = CinemaHall(id=1, screen_ids=[1])
    service = SeatBookingService(seat_amount_map, UPIPayStrategy())

    service.book_seat(user1, seat_no=1)
    print()
    service.release_seat(seat_no=1)
