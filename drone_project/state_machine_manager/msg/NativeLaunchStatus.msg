# SITL-only, read-only observation from PX4's actuator_armed uORB topic.
# Local wall time when the read-only listener query started. This timestamps
# the observation, not the native sample. Do not subtract native age from it.
builtin_interfaces/Time source_stamp
# Native-clock sample age, checked in its own domain; unknown fails closed.
uint32 sample_age_us
bool sample_age_valid
# Native timestamp progression independently prevents replay.
uint64 px4_timestamp
bool armed
bool lockdown
bool kill
bool termination
