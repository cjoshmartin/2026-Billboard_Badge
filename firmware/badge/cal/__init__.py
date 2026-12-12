"""The calendar's own code (docs/calendar-plan.md section 2.2).

BOOT is filled in by boot.py before anything else runs, and read by main.py:
    setup_requested  User A (GPIO39) was held at reset: open Wi-Fi setup (D-11)
    wake             contracts.WAKE_REASONS: timer, button, reset or power_on
    reset_cause      machine.reset_cause()
    wake_reason      machine.wake_reason()
    boot_ms          time.ticks_ms() when boot.py started
"""

BOOT = {}
