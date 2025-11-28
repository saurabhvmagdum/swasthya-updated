"""
Configuration module for Staff Scheduling Agent.

This module manages environment variables and configuration settings
for database connections and service parameters.
"""

import os
from typing import Optional


class Config:
    """
    Configuration class for the Staff Scheduling Agent.
    
    Attributes:
        DATABASE_URL: PostgreSQL connection string
        SERVICE_NAME: Identifier for this microservice
        LOG_LEVEL: Logging verbosity level
    """
    
    # Database Configuration
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/hospital_db"
    )
    
    # Service Configuration
    SERVICE_NAME: str = "staff-scheduling-agent"
    SERVICE_PORT: int = 8002
    
    # Logging Configuration
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    # Scheduling Constraints (Default Values)
    MIN_REST_HOURS: int = int(os.getenv("MIN_REST_HOURS", "12"))
    SHIFT_DURATION_HOURS: int = int(os.getenv("SHIFT_DURATION_HOURS", "8"))
    
    # Nurse-to-Patient Ratios (can be overridden by environment)
    # These are critical safety constraints
    DEFAULT_NURSE_TO_PATIENT_RATIO: float = float(
        os.getenv("NURSE_TO_PATIENT_RATIO", "1:4")  # 1 nurse per 4 patients
    )
    
    # Solver Configuration
    MAX_SOLVER_TIME_SECONDS: int = int(os.getenv("MAX_SOLVER_TIME_SECONDS", "30"))
    
    @classmethod
    def get_database_url(cls) -> str:
        """Returns the database connection URL."""
        return cls.DATABASE_URL
    
    @classmethod
    def validate(cls) -> bool:
        """
        Validates that all required configuration is present.
        
        Returns:
            bool: True if configuration is valid
        """
        if not cls.DATABASE_URL:
            raise ValueError("DATABASE_URL must be set")
        
        if cls.MIN_REST_HOURS < 8:
            raise ValueError("MIN_REST_HOURS must be at least 8 hours for safety")
        
        return True


# Validate configuration on module load
Config.validate()

