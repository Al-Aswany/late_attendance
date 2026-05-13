# Late Attendance

Late Attendance is a small ERPNext app for a hiring assessment. It checks late employee check-ins, fetches the current temperature for the employee's city, and sends a late-arrival email.

## Requirements

- ERPNext
- OpenWeatherMap API key

## Installation

```bash
bench --site <site> install-app late_attendance
bench --site <site> migrate
```

## Setup

1. Run migrate so the custom fields and DocType are created.
2. Open `Late Attendance Settings` in Desk.
3. Save your OpenWeatherMap API key in `OpenWeather API Key`.
4. Fill `custom_city` on employee records.

The scheduler runs every 15 minutes between `9:00 AM` and `11:59 PM`.

## Manual Check

```bash
bench --site <site> execute late_attendance.attendance.send_late_attendance_emails
```
