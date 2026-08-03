from enum import Enum


class TelemetryEvent(str, Enum):
    HEARTBEAT = "heartbeat"
    POWER_LOST = "power_lost"
    POWER_RESTORED = "power_restored"
    BOOT = "boot"


class FaultType(str, Enum):
    SPAN_FAULT = "SPAN_FAULT"
    DT_FAULT = "DT_FAULT"
    FEEDER_FAULT = "FEEDER_FAULT"
    DEVICE_FAILURE = "DEVICE_FAILURE"


class TicketStatus(str, Enum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    CREW_ASSIGNED = "CREW_ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"


class VerificationStatus(str, Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"


# ==========================================================
# Topology Availability
# ==========================================================

class TopologySource(str, Enum):
    RECORDED = "recorded"
    UNKNOWN = "unknown"