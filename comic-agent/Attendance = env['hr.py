Attendance = env['hr.attendance']

# Use real current date in production
today = datetime.date.today()

# Only run the report logic on the 1st or 15th
if today.day in (1, 15):

    # ---- Decide which period to run based on today's day ----
    #  - If today == 15  -> report 1–14 of THIS month
    #  - If today == 1   -> report 15–EOM of LAST month
    if today.day == 15:
        # 1–14 of this month (end is exclusive bound)
        period_start_date = today.replace(day=1)
        period_end_date   = today.replace(day=15)   # exclusive -> covers 1–14
    else:
        # 15–EOM of previous month
        first_this_month  = today.replace(day=1)
        last_prev_month   = first_this_month - datetime.timedelta(days=1)
        period_start_date = last_prev_month.replace(day=15)
        period_end_date   = first_this_month        # exclusive -> covers 15–EOM

    # Turn into datetimes
    period_start = datetime.datetime.combine(period_start_date, datetime.time.min)
    period_end   = datetime.datetime.combine(period_end_date,   datetime.time.min)

    domain = [
        ('check_in', '>=', period_start),
        ('check_in', '<',  period_end),
        ('check_out', '!=', False),
    ]

    records = Attendance.search(domain)

    # employee -> hours_float (totaled for entire period)
    employee_hours = {}
    total_hours = 0.0

    for rec in records:
        if not rec.check_in or not rec.check_out:
            continue

        # compute hours from check_in / check_out
        delta = rec.check_out - rec.check_in
        hours = delta.total_seconds() / 3600.0
        if hours <= 0:
            continue

        total_hours += hours

        emp_name = rec.employee_id and rec.employee_id.name or 'Unknown'
        employee_hours[emp_name] = employee_hours.get(emp_name, 0.0) + hours

    def format_hours(float_hours):
        total_minutes = int(round(float_hours * 60))
        h = total_minutes // 60
        m = total_minutes % 60
        return "%d hr, %d min" % (h, m)

    lines = []
    lines.append("=" * 70)
    lines.append("ATTENDANCE REPORT")
    lines.append("=" * 70)
    lines.append("")
    lines.append("Period: %s to %s" % (period_start_date, period_end_date - datetime.timedelta(days=1)))
    lines.append("")
    lines.append("Total Hours (All Employees): %s" % (format_hours(total_hours)))
    lines.append("")
    lines.append("-" * 70)
    lines.append("HOURS BY EMPLOYEE")
    lines.append("-" * 70)
    lines.append("")

    for emp_name in sorted(employee_hours.keys()):
        hours = employee_hours[emp_name]
        lines.append("%s: %s" % (emp_name, format_hours(hours)))

    lines.append("")
    lines.append("=" * 70)

    body_text = "\n".join(lines)

    Mail = env['mail.mail']
    mail_vals = {
        'subject': 'Attendance Report %s to %s' % (
            period_start_date,
            period_end_date - datetime.timedelta(days=1),
        ),
        'body_html': '<pre>%s</pre>' % body_text,
        'email_to': 'rachaeb@rocheaccounting.net, james@patternagentic.ai, jalen@patternagentic.ai',
    }
    Mail.create(mail_vals).send()

    result = body_text

else:
    # Not a report day (2–14, 16–31)
    result = "Not a report day (today = %s)" % today