from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def setup_customizations():
	custom_fields = {
		"Employee": [
			{
				"fieldname": "custom_city",
				"label": "City",
				"fieldtype": "Data",
				"insert_after": "current_address",
			}
		],
		"Employee Checkin": [
			{
				"fieldname": "custom_late_entry_email_sent",
				"label": "Late Entry Email Sent",
				"fieldtype": "Check",
				"default": "0",
				"hidden": 1,
				"read_only": 1,
				"insert_after": "attendance",
			}
		],
	}

	create_custom_fields(custom_fields, update=True, ignore_validate=True)
