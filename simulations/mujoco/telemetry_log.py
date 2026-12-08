"""Record rate updates and output stop events on the simulation clock."""

import csv

AXES = ("roll", "pitch", "yaw")
SETPOINT_COLUMNS = tuple(f"setpoint_{axis}_radps" for axis in AXES)
TRUE_RATE_COLUMNS = tuple(f"true_rate_{axis}_radps" for axis in AXES)
FILTERED_COLUMNS = tuple(f"gyro_filtered_{axis}_radps" for axis in AXES)
PID_COLUMNS = tuple(f"pid_{axis}" for axis in AXES)
RESIDUAL_COLUMNS = tuple(f"residual_{axis}" for axis in AXES)
MOTOR_COLUMNS = tuple(f"motor_{index}_thrust_norm" for index in range(1, 5))
TILT_COLUMNS = (
    *(f"tilt_q_{axis}" for axis in "wxyz"),
    "tilt_target_roll_rad",
    "tilt_target_pitch_rad",
    "tilt_error_x",
    "tilt_error_y",
    "tilt_rate_x_radps",
    "tilt_rate_y_radps",
)
STATE_COLUMNS = ("height_m", "contacts")
TRUE_ATTITUDE_COLUMNS = tuple(f"true_q_flu_to_world_{axis}" for axis in "wxyz")
COLUMNS = (
    "t_sim_us",
    "segment",
    "event",
    "command_source",
    "command_mode",
    "throttle",
    "setpoint_roll_rad",
    "setpoint_pitch_rad",
    *SETPOINT_COLUMNS,
    "pid_sample_us",
    "pid_dt_us",
    *TRUE_RATE_COLUMNS,
    *FILTERED_COLUMNS,
    *PID_COLUMNS,
    *RESIDUAL_COLUMNS,
    *MOTOR_COLUMNS,
    *TILT_COLUMNS,
    *TRUE_ATTITUDE_COLUMNS,
)


class TelemetryLog:
    def __init__(self, stream, log_state):
        self.writer = csv.DictWriter(stream, COLUMNS + (STATE_COLUMNS if log_state else ()))
        self.writer.writeheader()
        self.log_state = log_state

    def write(self, t_us, segment, fields):
        if fields:
            self.writer.writerow({"t_sim_us": t_us, "segment": segment, **fields})

    def rate_fields(self, sample, command, source, motors, true_rate, data):
        fields = {
            "command_source": source,
            "command_mode": "rate" if command.tilt_rad is None else "attitude",
            "throttle": command.throttle,
            "pid_sample_us": sample.sample_us,
            "pid_dt_us": sample.dt_us,
            **dict(zip(SETPOINT_COLUMNS, sample.setpoint_radps)),
            **dict(zip(TRUE_RATE_COLUMNS, true_rate)),
            **dict(zip(FILTERED_COLUMNS, sample.gyro_radps)),
            **dict(zip(PID_COLUMNS, sample.pid)),
            **dict(zip(RESIDUAL_COLUMNS, sample.residual)),
            **dict(zip(MOTOR_COLUMNS, motors)),
        }
        if command.tilt_rad is not None:
            fields["setpoint_roll_rad"], fields["setpoint_pitch_rad"] = command.tilt_rad
        if self.log_state:
            fields.update(zip(STATE_COLUMNS, (data.qpos[2], data.ncon)))
        return fields
