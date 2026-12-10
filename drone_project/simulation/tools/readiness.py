"""Ground and source evidence used by the isolated SITL scenario runner."""


def ground_checks(drone, safety):
    return (
        ('native_preflight_checks_failed', drone and drone.pre_flight_checks_pass),
        ('ground_state_unconfirmed', drone and drone.land_detected_fresh and drone.landed and not drone.armed),
        ('estimator_invalid', drone and drone.local_position_fresh and drone.position_valid
         and not drone.local_position_invalid and not drone.local_velocity_invalid),
        ('sensors_unhealthy', safety and safety.telemetry_healthy and safety.position_healthy
         and safety.gnss_healthy and safety.battery_healthy),
        ('safety_ground_unconfirmed', safety and safety.landed and not safety.px4_failsafe_active),
        ('command_pending', drone and not drone.command_pending),
    )
