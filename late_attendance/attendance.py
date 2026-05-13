from datetime import datetime, time

import frappe
import httpx
from frappe.utils import format_time, get_datetime, now_datetime


WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"


def send_late_attendance_emails():
	logger = frappe.logger("late_attendance", allow_site=True)
	api_key = get_weather_api_key()

	if not api_key:
		logger.warning("Late attendance job skipped because openweather_api_key is not configured.")
		return {"checked": 0, "sent": 0, "skipped": 0}

	today = now_datetime().date()
	start_of_day = datetime.combine(today, time.min)
	late_cutoff = datetime.combine(today, time(hour=9))
	end_of_day = datetime.combine(today, time.max)

	late_checkins = get_today_late_checkins(start_of_day, late_cutoff, end_of_day)
	result = {"checked": len(late_checkins), "sent": 0, "skipped": 0}

	for checkin in late_checkins:
		employee = get_employee_contact(checkin.employee)
		if not employee:
			logger.warning("Employee %s was not found.", checkin.employee)
			result["skipped"] += 1
			continue

		if employee.status != "Active":
			logger.info("Employee %s skipped because status is %s.", checkin.employee, employee.status)
			result["skipped"] += 1
			continue

		city = employee.custom_city
		if not city:
			logger.warning("Employee %s skipped because custom_city is empty.", checkin.employee)
			result["skipped"] += 1
			continue

		recipient = employee.company_email or employee.personal_email or employee.user_id
		if not recipient:
			logger.warning("Employee %s skipped because no email address is available.", checkin.employee)
			result["skipped"] += 1
			continue

		temperature = get_weather(city, api_key, logger)
		if temperature is None:
			result["skipped"] += 1
			continue

		send_late_email(
			recipient=recipient,
			employee_name=employee.employee_name or checkin.employee_name or checkin.employee,
			checkin_time=get_datetime(checkin.time),
			city=city,
			temperature=temperature,
		)
		mark_late_checkins_sent(checkin.employee, late_cutoff, end_of_day)
		frappe.db.commit()
		result["sent"] += 1

	return result


def get_weather_api_key():
	try:
		settings = frappe.get_cached_doc("Late Attendance Settings")
	except Exception:
		settings = None

	if settings:
		api_key = settings.get_password("openweather_api_key")
		if api_key:
			return api_key

	return getattr(frappe.conf, "openweather_api_key", None)


def get_today_late_checkins(start_of_day, late_cutoff, end_of_day):
	checkins = frappe.get_all(
		"Employee Checkin",
		filters={
			"time": ["between", [start_of_day, end_of_day]],
			"log_type": "IN",
			"custom_late_entry_email_sent": 0,
		},
		fields=["name", "employee", "employee_name", "time"],
		order_by="time asc",
	)

	late_checkins = []
	seen_employees = set()

	for checkin in checkins:
		checkin_time = get_datetime(checkin.time)
		if checkin_time <= late_cutoff:
			continue
		if checkin.employee in seen_employees:
			continue
		seen_employees.add(checkin.employee)
		late_checkins.append(checkin)

	return late_checkins


def get_employee_contact(employee):
	return frappe.db.get_value(
		"Employee",
		employee,
		[
			"employee_name",
			"status",
			"company_email",
			"personal_email",
			"user_id",
			"custom_city",
		],
		as_dict=True,
	)


def get_weather(city, api_key, logger):
	try:
		response = httpx.get(
			WEATHER_URL,
			params={"q": city, "appid": api_key, "units": "metric"},
			timeout=10.0,
		)
		response.raise_for_status()
		data = response.json()
	except Exception as exc:
		logger.warning("Weather lookup failed for %s: %s", city, exc)
		return None

	temperature = (data.get("main") or {}).get("temp")
	if temperature is None:
		logger.warning("Weather lookup for %s did not return a temperature.", city)
		return None

	return float(temperature)


def send_late_email(*, recipient, employee_name, checkin_time, city, temperature):
	message = (
		f"Dear {employee_name},<br><br>"
		f"Our records show that you checked in today at {format_time(checkin_time)}.<br>"
		f"Your recorded city is {city}, and the current temperature there is {temperature:.1f}°C.<br><br>"
		"Please make sure to arrive on time.<br><br>"
		"Regards"
	)

	frappe.sendmail(
		recipients=[recipient],
		subject="Late Check-in Notification",
		message=message,
	)


def mark_late_checkins_sent(employee, late_cutoff, end_of_day):
	checkins = frappe.get_all(
		"Employee Checkin",
		filters={
			"employee": employee,
			"time": ["between", [late_cutoff, end_of_day]],
			"log_type": "IN",
			"custom_late_entry_email_sent": 0,
		},
		fields=["name", "time"],
	)

	for checkin in checkins:
		if get_datetime(checkin.time) <= late_cutoff:
			continue
		frappe.db.set_value(
			"Employee Checkin",
			checkin.name,
			"custom_late_entry_email_sent",
			1,
			update_modified=False,
		)
