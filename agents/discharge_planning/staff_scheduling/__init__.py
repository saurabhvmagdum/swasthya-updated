"""
Staff Scheduling Agent

This agent optimizes hospital staff rosters using constraint programming.
It ensures safe nurse-to-patient ratios while balancing workload fairly.
"""

__version__ = "1.0.0"
__author__ = "Hospital AI System"

from .scheduler import StaffScheduler, StaffMember, Shift, ScheduleResult
from .config import Config

__all__ = [
    "StaffScheduler",
    "StaffMember", 
    "Shift",
    "ScheduleResult",
    "Config"
]

