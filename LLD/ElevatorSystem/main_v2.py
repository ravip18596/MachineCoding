# Desgin
# Mutiple elevators
# Multi set elevators serving low-rise floors and high rise floors separately
# We will implement zone dispatch algo for selecting which elevator car to select. Strategy design pattern will be used
# We will implement LOOK elevator car scheduling algo
# LOOK will allow elevator to service all ride requests in up and down directions without having to do full round from lobby
# to top and top to lobby.
import random
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from typing import Dict, List, Set
from enum import Enum, auto
import heapq

class Direction(Enum):
    UP = auto()
    DOWN = auto()
    IDLE = auto()


@dataclass
class ElevatorCar:
    car_no: int
    direction: Direction = Direction.IDLE
    current_floor: int = 1
    up_floors: List[int] = field(default_factory=list)
    down_floors: List[int] = field(default_factory=list)

    def add_stop(self, target_floor: int):
        if target_floor > self.current_floor:
            if target_floor not in self.up_floors:
                heapq.heappush(self.up_floors, target_floor)
            if self.direction == Direction.IDLE:
                self.direction = Direction.UP

        elif target_floor < self.current_floor:
            if -target_floor not in self.down_floors:
                heapq.heappush(self.down_floors, -target_floor)
            if self.direction == Direction.IDLE:
                self.direction = Direction.DOWN

    def step(self):
        if self.direction == Direction.UP:
            if len(self.up_floors) > 0:
                serviced_floor = heapq.heappop(self.up_floors)
                self.current_floor = serviced_floor
                print(f"Elevator car:{self.car_no} services floor: {serviced_floor} in UP direction")
                if len(self.up_floors) == 0:
                    self.direction = Direction.DOWN if len(self.down_floors) > 0 else Direction.IDLE
            elif len(self.up_floors) == 0:
                self.direction = Direction.DOWN if len(self.down_floors) > 0 else Direction.IDLE

        elif self.direction == Direction.DOWN:
            if len(self.down_floors) > 0:
                serviced_floor = -heapq.heappop(self.down_floors)
                self.current_floor = serviced_floor
                print(f"Elevator car:{self.car_no} services floor: {serviced_floor} in DOWN direction")
                if len(self.down_floors) == 0:
                    self.direction = Direction.UP if len(self.up_floors) > 0 else Direction.IDLE
            elif len(self.down_floors) == 0:
                self.direction = Direction.UP if len(self.up_floors) > 0 else Direction.IDLE

    def pending_stop_counts(self):
        return len(self.up_floors) + len(self.down_floors)

@dataclass
class DispatchStrategy(ABC):
    @abstractmethod
    def select_elevator_car(self, src, dest: int) -> int:
        pass

@dataclass
class ZoneDispatchStrategy(DispatchStrategy):
    zone_config: Dict[str, List[int]]
    floor_config: Dict[str, Set[int]]

    def select_elevator_car(self, src, dest: int) -> int:
        if src == dest:
            raise ValueError("src can't be same as destination")

        assigned_zone = None
        for zone, floors in self.floor_config.items():
            if src in floors and dest in floors:
                assigned_zone = zone
                break

        if assigned_zone is None:
            raise ValueError(f"No elevator zone serves both floor {src} and floor {dest}")

        elevator_cars = self.zone_config[assigned_zone]
        return random.choice(elevator_cars)

class ElevatorService:
    def __init__(self, car_ids: List[int], dispatch_strategy: DispatchStrategy):
        self.cars: Dict[int, ElevatorCar] = {car_id: ElevatorCar(car_id) for car_id in car_ids}
        self.dispatch_strategy = dispatch_strategy

    def step(self):
        for car in self.cars.values():
            car.step()

    def request_ride(self, src, dest: int):
        print(f"[request_ride] ride assigned from {src} to {dest}")
        selected_car_id = self.dispatch_strategy.select_elevator_car(src, dest)
        print(f"[request_ride] dispatched elevator car is {selected_car_id}")
        selected_car = self.cars[selected_car_id]

        selected_car.add_stop(src)
        selected_car.add_stop(dest)

        print(f"selected car state: {selected_car}\n")


if __name__ == '__main__':
    zone_config = {
        'low-rise': [1,2],
        'high-rise': [3,4]
    }

    floor_config = {
        'low-rise': set([i for i in range(1, 11)]),
        'high-rise': {1}.union(set([i for i in range(11, 21)]))
    }

    zone_config = ZoneDispatchStrategy(zone_config, floor_config)
    service = ElevatorService(car_ids=[1,2,3,4], dispatch_strategy=zone_config)
    service.request_ride(1, 9)
    service.step()
    service.request_ride(1, 12)
    service.step()
    service.request_ride(18, 11)
    service.step()
    service.request_ride(15, 12)
    service.step()