import math


class SensorBiasTracker:
    """Shared on/off logic for a sensor bias fault (temperature or pH).

    A sensor bias appears as a sudden step in the reading, so the reading
    is compared with the one 2 readings ago, as a z-score.

    ON  : jump of at least enterJumpZ in either direction.
    OFF : jump of at least leaveJumpZ in the opposite direction
          (the bias being removed).
    REST: after switching off, wait restReadings before it can switch on
          again, so the reading settling down isn't seen as a new fault.
    enterDevZ / leaveDevZ: (optional) to switch on / off, the reading must
          also land at least this far from setpoint, in the direction of
          the jump.
    """

    def __init__(self, scale, median, enterJumpZ, leaveJumpZ,
                 restReadings=3, enterDevZ=None, leaveDevZ=None):
        self.scale = scale            # robust sigma = 1.4826 * MAD
        self.median = median          # normal offset from setpoint
        self.enterJumpZ = enterJumpZ
        self.leaveJumpZ = leaveJumpZ
        self.restReadings = restReadings
        self.enterDevZ = enterDevZ
        self.leaveDevZ = leaveDevZ

        self.on = False
        self.direction = 0            # 0 = reading fell, 1 = reading rose
        self.restLeft = 0
        self.hist = []                # last 3 readings

    def reset(self, restReadings):
        """Clear state, e.g. after a commanded setpoint change."""
        self.on = False
        self.direction = 0
        self.restLeft = restReadings
        self.hist = []

    @staticmethod
    def _farEnough(devZ, up, limit):
        if limit is None:
            return True
        return devZ > limit if up else devZ < -limit

    def update(self, value, setpoint):
        devZ = (value - setpoint - self.median) / self.scale

        if len(self.hist) >= 2:
            jumpZ = (value - self.hist[-2]) / (self.scale * math.sqrt(2))

            if self.on:
                if self.direction == 0:   # fell when it switched on, so look for a rise
                    opposite = jumpZ > self.leaveJumpZ and self._farEnough(devZ, True, self.leaveDevZ)
                else:
                    opposite = jumpZ < -self.leaveJumpZ and self._farEnough(devZ, False, self.leaveDevZ)
                if opposite:
                    self.on = False
                    self.restLeft = self.restReadings

            elif self.restLeft > 0:
                self.restLeft -= 1

            elif jumpZ < -self.enterJumpZ and self._farEnough(devZ, False, self.enterDevZ):
                self.on, self.direction = True, 0

            elif jumpZ > self.enterJumpZ and self._farEnough(devZ, True, self.enterDevZ):
                self.on, self.direction = True, 1

        self.hist.append(value)
        del self.hist[:-3]
        return [self.on, self.direction]


class Detector:
    def __init__(self):
        # nofaults baseline values calculated using calculateNoFaultsMetrics.py
        self.TEMP_MEDIAN = -0.00034621364787312814
        self.TEMP_MAD = 0.009830006040211003
        self.PH_MEDIAN = -0.020890761255869528
        self.PH_MAD = 0.08445464834917082
        self.PWM_MEDIAN = 0.46291681677249397
        self.ENERGY_MAD = 0.0006175199430662991
        # robust sigma = 1.4826 * MAD
        self._tempScale = 1.4826 * self.TEMP_MAD
        self._phScale = 1.4826 * self.PH_MAD
        self._energyScale = 1.4826 * self.ENERGY_MAD

        # ---- temperature bias: jump on (landing off setpoint), opposite jump off ----
        self.temp = SensorBiasTracker(
            scale=self._tempScale, median=self.TEMP_MEDIAN,
            enterJumpZ=24.0,   # ~0.5 degC over 2 readings
            leaveJumpZ=97.0,   # ~2.0 degC the opposite way
            enterDevZ=35.0,    # must land ~0.5 degC off setpoint to switch on
        )
        self.tempSetpointRest = 30   # ignore jumps for 30 readings after a setpoint change
        self.lastSetpoints = None

        # ---- pH bias: same rule; pH is noisier, so the distance check applies on and off ----
        self.ph = SensorBiasTracker(
            scale=self._phScale, median=self.PH_MEDIAN,
            enterJumpZ=4.5,    # ~0.8 pH over 2 readings
            leaveJumpZ=8.5,    # ~1.5 pH the opposite way
            enterDevZ=6.0,     # ~0.75 pH from setpoint
            leaveDevZ=6.0,
        )

        # ---- heater power loss: energy delivered vs expected ----
        self.heaterEffExpected = 0.0036  # healthy energy / (pwm * samples)
        self.heaterEnterZ = -5.0         # healthy ~0 z, power loss ~-10 z
        self.heaterState = False

        self.flagged = {}

    def isThereAnAnomaly(self, decodedDataLine):
        temp = decodedDataLine["temperature_C"]["mean"]
        ph = decodedDataLine["pH"]["mean"]
        pwm = decodedDataLine["actuators_avg"]["heater_pwm"]
        setpointValues = decodedDataLine["setpoints"]

        # a commanded setpoint change is a legitimate transient, not a fault
        setpoints = tuple(setpointValues.values())
        if self.lastSetpoints is not None and setpoints != self.lastSetpoints:
            self.temp.reset(self.tempSetpointRest)
        self.lastSetpoints = setpoints

        tempState = self.temp.update(temp, setpointValues["temperature_C"])
        phState = self.ph.update(ph, setpointValues["pH"])

        energy = decodedDataLine.get("heater_energy_Wh")
        samples = decodedDataLine.get("window", {}).get("samples")
        if energy is not None and samples and pwm > 0:
            expected = self.heaterEffExpected * pwm * samples
            scale = self._energyScale * (pwm / self.PWM_MEDIAN)
            energyZ = (energy - expected) / scale
            self.heaterState = energyZ < self.heaterEnterZ

        self.flagged = {
            "therm_voltage_bias": tempState,
            "ph_offset_bias": phState,
            "heater_power_loss": self.heaterState,
        }
        return self.flagged