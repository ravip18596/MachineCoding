import threading
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, Set, Tuple, Union


class VehicleType(Enum):
    TWO_WHEELER = auto()
    FOUR_WHEELER = auto()

class VehicleRate(Enum):
    TWO_WHEELER = 30
    FOUR_WHEELER = 50

class ParkingState(Enum):
    EMPTY = auto()
    BOOKED = auto()

class PaymentStatus(Enum):
    SUCCESS = auto()
    FAILURE = auto()

@dataclass
class ParkingSlot:
    id: int
    vehicle_type: VehicleType
    parking_state: ParkingState = ParkingState.EMPTY
    vehicle_no: str = 'empty'
    expires_at: float = 0.0


@dataclass
class ParkingFloor:
    id: int
    slot_map: Dict[int, ParkingSlot] = field(default_factory=dict)
    available_2w_slots: Set[int] = field(default_factory=set)
    available_4w_slots: Set[int] = field(default_factory=set)
    _lock: threading.RLock = field(default_factory=threading.RLock)

@dataclass
class ParkingLot:
    floor_map: Dict[int, ParkingFloor] = field(default_factory=dict)

@dataclass
class PaymentReceipt:
    amt: float
    floor_id: int
    slot_id: int
    payment_status: PaymentStatus = PaymentStatus.SUCCESS
    id: str = field(default_factory=lambda: uuid.uuid4().hex)


class PaymentStrategy(ABC):
    @abstractmethod
    def pay(self, amt: float, floor_id, slot_id) -> PaymentReceipt: pass

@dataclass
class UPIPaymentStrategy(PaymentStrategy):
    vpa: str

    def pay(self, amt: float, floor_id, slot_id) -> PaymentReceipt:
        receipt = PaymentReceipt(amt=amt, floor_id=floor_id, slot_id=slot_id)
        print(f"[PG] Payment of amt: {amt} successful to upi address. {self.vpa}")
        return receipt


class SlotBookingService:
    def __init__(self, parking_lot: ParkingLot, payment_strategy: PaymentStrategy, default_parking_time: int, num_slots: int):
        self.parking_lot = parking_lot
        self.payment_strategy = payment_strategy
        floor_ids = list(self.parking_lot.floor_map.keys())
        self.floor_queue = [(floor_id, num_slots) for floor_id in floor_ids]
        self.default_parking_time = default_parking_time
        self.num_slots = num_slots

    def book_slot(self, vehicle_no: str, vehicle_type: VehicleType) -> Tuple[ParkingSlot, PaymentReceipt]:
        if not self.floor_queue:
            raise ValueError("All slots are booked")

        floor_id, slots = self.floor_queue[-1]
        floor = self.parking_lot.floor_map[floor_id]

        with floor._lock:
             slot_id = 0
             if vehicle_type == VehicleType.TWO_WHEELER:
                 slot_id = floor.available_2w_slots.pop()
             elif vehicle_type == VehicleType.FOUR_WHEELER:
                 slot_id = floor.available_4w_slots.pop()

             slot = floor.slot_map[slot_id]
             if slot.parking_state != ParkingState.EMPTY:
                 raise ValueError("Parking slot is not empty. Choose another one")
             slot.vehicle_no = vehicle_no
             now = time.time()
             slot.expires_at = now + self.default_parking_time
             slot.parking_state = ParkingState.BOOKED
             # when vehicle is parked at the slot then update the floor_queue
             if slots > 1:
                 slots -= 1
                 self.floor_queue[-1] = (floor_id, slots)
             elif slots == 1:
                 self.floor_queue.pop()


        rate = VehicleRate.TWO_WHEELER.value if vehicle_type == VehicleType.TWO_WHEELER else VehicleRate.FOUR_WHEELER.value
        amt = round(self.default_parking_time * rate, 2)
        receipt = self.payment_strategy.pay(amt, floor_id, slot_id)
        return slot, receipt

    def release_slot(self, slot_id: int, floor_id: int) -> Union[PaymentReceipt, None]:
        floor = self.parking_lot.floor_map[floor_id]
        slot = floor.slot_map[slot_id]

        now = time.time()
        with floor._lock:
            if slot.parking_state != ParkingState.BOOKED:
                raise ValueError("Release request invalid. Seat is not booked.")

            slot.vehicle_no = 'empty'
            slot.parking_state = ParkingState.EMPTY
            if slot.vehicle_type == VehicleType.TWO_WHEELER:
                floor.available_2w_slots.add(slot_id)
            else:
                floor.available_4w_slots.add(slot_id)

            for i, (fid, slots) in enumerate(self.floor_queue):
                if fid == floor_id:
                    if slots + 1 <= self.num_slots:
                        self.floor_queue[i] = (fid, slots + 1)

            t = (now - slot.expires_at)
            if t < 0:
                slot.expires_at = 0.0
                # vehicle going early, marking slot again as empty
                return None

            slot.expires_at = 0.0
            rate = VehicleRate.TWO_WHEELER.value if slot.vehicle_type == VehicleType.TWO_WHEELER else VehicleRate.FOUR_WHEELER.value
            pending_amt = round(t * rate, 2)

        receipt = self.payment_strategy.pay(pending_amt, floor_id=floor_id, slot_id=slot_id)
        return receipt


if __name__ == '__main__':
    slots = 100
    floors = 4
    default_wait_time = 2

    parking_lot = ParkingLot()
    for floor_id in range(floors):
        floor = ParkingFloor(id=floor_id)
        for slot_id in range(slots//2):
            floor.slot_map[slot_id] = ParkingSlot(
                id=slot_id,
                vehicle_type=VehicleType.TWO_WHEELER
            )
            floor.available_2w_slots.add(slot_id)

        for slot_id in range((slots//2), slots):
            floor.slot_map[slot_id] = ParkingSlot(
                id=slot_id,
                vehicle_type=VehicleType.FOUR_WHEELER
            )
            floor.available_4w_slots.add(slot_id)
        parking_lot.floor_map[floor_id] = floor

    upi_pay_strategy = UPIPaymentStrategy(vpa="abc@ybl")
    service = SlotBookingService(parking_lot, upi_pay_strategy, default_parking_time=default_wait_time, num_slots=slots)
    parking_slot, receipt = service.book_slot("DL9CBB5204", VehicleType.FOUR_WHEELER)

    print(parking_slot)
    print(receipt)

    time.sleep(3)
    receipt = service.release_slot(parking_slot.id, receipt.floor_id)
    print(receipt)