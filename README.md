# T330 Reader (Home Assistant / HACS)

Custom integration for reading a Landis+Gyr Ultraheat T330 via an optical probe on a serial port.

## Installation (HACS)

1. Add this repository as a custom repository in HACS (Integration).
2. Install **T330 Reader**.
3. Restart Home Assistant.
4. Add the integration via **Settings → Devices & services → Add integration**.

## Configuration

You will be asked for:

- **Serial port** (e.g. `/dev/ttyUSB0`)
- **Scan interval** in seconds

## Notes

- Make sure the Home Assistant user has permission to access the serial device. On many Linux systems,
  adding the user to the `dialout` group is sufficient.

