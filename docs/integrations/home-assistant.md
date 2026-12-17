# Home Assistant REST sensors

Set `tankwhisperer_authorization` in Home Assistant's `secrets.yaml` to the full `Bearer <token>` string. Use the Pi's LAN IP when mDNS is unavailable. Skip the `headers` section only when explicitly using the trusted-LAN read option.

```yaml
rest:
  - resource: http://tankwhisperer.local:8080/api/v1/measurement
    scan_interval: 60
    timeout: 5
    headers:
      Authorization: !secret tankwhisperer_authorization
    sensor:
      - name: TankWhisperer Volume
        unique_id: tankwhisperer_volume
        unit_of_measurement: L
        device_class: volume
        state_class: measurement
        availability: >-
          {{ value_json.valid and not value_json.stale and not value_json.demo }}
        value_template: "{{ value_json.volume_liters }}"
      - name: TankWhisperer Fill Level
        unique_id: tankwhisperer_fill_level
        unit_of_measurement: "%"
        state_class: measurement
        availability: >-
          {{ value_json.valid and not value_json.stale and not value_json.demo }}
        value_template: "{{ value_json.fill_percent }}"
```

Check configuration and reload after editing. On a calibrated bench setup, compare a good reading and deliberately disconnect the sensor. Verify that both sensors become unavailable after a failed cycle. Validation on a Home Assistant instance is part of the release gate.
