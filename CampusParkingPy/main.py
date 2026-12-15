"""Campus Parking Management System - Phase 3 prototype.

Run:  python main.py            (uses the data/ folder)
      python main.py demo_data  (uses another folder)
"""
import sys

from parking.controllers.app_controller import AppController
from parking.controllers.parking_system import ParkingSystem
from parking.storage.data_store import JsonDataStore
from parking.storage.sample_data import create_sample_data
from parking.utils.clock import SystemClock
from parking.views.console_view import ConsoleView


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "data"
    store = JsonDataStore(folder)
    data = store.load()
    if data is None:
        data = create_sample_data()  # first run: start with the demo accounts
        store.save(data)

    system = ParkingSystem(data, SystemClock())  # Model + business rules
    view = ConsoleView()                         # View
    AppController(system, store, view).run()     # Controller


if __name__ == "__main__":
    main()
