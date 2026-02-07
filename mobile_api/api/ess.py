import frappe, json
from frappe.utils import get_link_to_form, now_datetime, nowdate, get_first_day, get_last_day, flt
from frappe import _
from hrms.hr.doctype.upload_attendance.upload_attendance import get_active_employees
from hrms.hr.report.monthly_attendance_sheet.monthly_attendance_sheet import get_attendance_status_for_summarized_view
from hrms.hr.doctype.leave_application.leave_application import get_leave_details
from frappe.utils.print_format import download_pdf
from datetime import datetime
from frappe.desk.query_report import run

month_list = ['January','February','March','April','May','June','July','August','September','October','November','December']

@frappe.whitelist()
def get_employee_details(employee):
    if frappe.db.exists("Employee",employee):
        emp_details = frappe.db.sql('''select * from `tabEmployee` where name =%s ''',employee,as_dict=True)[0]
        emp_details['current_month'] = month_list[frappe.utils.get_datetime().month -1]
    # format dates
        if emp_details['date_of_birth']:
            emp_details['date_of_birth'] = frappe.format(emp_details['date_of_birth'])
        if emp_details['date_of_joining']:
            emp_details['date_of_joining'] = frappe.format(emp_details['date_of_joining'])
        # get employee leave balances
        # get holidays for this month
        emp_details.is_hr = frappe.db.get_value("Designation",emp_details.designation,'hr')
        if emp_details.is_hr:
            emp_details.admin_section = get_hr_admin_data()
        emp_details.connections, emp_details.reports = get_connections(employee)
        emp_details.approvals = get_approval_doc()
        return emp_details
    else:
        return []

# @frappe.whitelist()
# def get_attendance_status_for_summarized_view_1(employee: str, filters: Filters, holidays: List) -> Dict:
#     attendance_summary =  get_attendance_status_for_summarized_view_1(employee: str, filters: Filters, holidays: List)
#     if not attendance_summary:
#         attendance_summary = {
#                             'Total present': 0.0,
#                             'Total leaves': 0.0,
#                             'Total absent': 0.0,
#                             'Total holidays': 0.0,
#                             'Unmarked days': 0.0
#                             }
#     return attendance_summary

@frappe.whitelist()
def get_connections(employee):
    connections = []
    reports = []
    _connections = frappe.db.get_all('Global Search DocType',filters={'parent':'ESS Portal Setting'},fields=['document_type','idx'])
    _reports = frappe.db.get_all('Report Link',filters={'parent':'ESS Portal Setting'},fields=['report','idx'])
    if _connections:
        sortes_connections = sorted(_connections, key=lambda d: d['idx'])
        connections = [list(x.values())[0] for x in sortes_connections]
    if _reports:
        sortes_reports = sorted(_reports, key=lambda d: d['idx'])
        reports = [list(x.values())[0] for x in _reports]
    return connections, reports

@frappe.whitelist()
def checkin(employee,log_type,currentLocation=None,lat=None,long=None):
    checkin_doc = frappe.new_doc("Employee Checkin")
    checkin_doc.employee = employee
    checkin_doc.log_type = log_type
    checkin_doc.time = now_datetime()
    if currentLocation:
        frappe.log_error("Current Location",currentLocation)
    if lat and long:
        checkin_doc.longitude = long
        checkin_doc.lattitude = lat
    try:
        checkin_doc.insert()
        checkin_link = get_link_to_form("Employee Checkin",checkin_doc.name)
        frappe.msgprint("{0} Created".format(checkin_link))
        return {"success":True,"docname":checkin_doc.name}
    except:
        error_log = frappe.log_error(frappe.get_traceback())
        error_log_link = get_link_to_form("Error Log",error_log.name)
        frappe.msgprint("{0} Created".format(error_log_link))
        return {"success":False,"docname":error_log.name}

@frappe.whitelist()
def holiday_for_month(employee):
    holiday_list = frappe.db.get_value("Employee",employee,"holiday_list")
    month_first_date = get_first_day(nowdate())
    month_last_date = get_last_day(nowdate())
    frappe.db.get_value("Employee",employee,"holiday_list")
    months_holidays = frappe.db.sql('''
              select holiday_date, description
              from `tabHoliday`
              where holiday_date >= %(from)s and holiday_date <= %(to)s
              and parent = %(holiday_list)s
              and weekly_off =0
              order by holiday_date asc
              ''',{
                  "from":month_first_date,
                  "to":month_last_date,
                  "holiday_list":holiday_list
                  },as_dict=True)
    def get_day(data):
        print(data)
        data['day'] = data['holiday_date'].strftime('%d-%m')
        # data['day'] = data['holiday_date'].day
    list(map(get_day,months_holidays))
    return months_holidays


@frappe.whitelist()
def create_leave_application(info):
    info = frappe.parse_json(info)
    keys = ['employee','from_date','to_date','leave_approver','status','description']

    for key in keys:
        if key not in info:
            info[key] = None

    leave_application_doc = frappe.new_doc("Leave Application")
    leave_application_doc.update(info)
    leave_application_doc.leave_approver = frappe.get_value("Employee","HR-EMP-00001","leave_approver")
    try:
        leave_application_doc.insert()
        leave_application_doc_link = get_link_to_form("Leave Application",leave_application_doc.name)
        frappe.msgprint("{0} Created".format(leave_application_doc_link))
        return leave_application_doc_link
    except:
        error_log = frappe.log_error(frappe.get_traceback())
        error_log_link = get_link_to_form("Error Log",error_log.name)
        frappe.msgprint("{0} Created".format(error_log_link))
        return error_log_link

@frappe.whitelist()
def last_checkin_type(employee,company):
    checkinType = "OUT"
    today = nowdate()
    checkin_for_the_day = frappe.db.sql("""
                                        SELECT name, time , log_type
                                        from `tabEmployee Checkin`
                                        where date(time) BETWEEN date(%(today)s) AND date(%(today)s)
                                        AND employee =%(employee)s
                                        order by time asc
                                        """,
                                        {"today":today,"employee":employee},as_dict=1)
    if checkin_for_the_day:
        for row in checkin_for_the_day:
            checkinType = row.log_type
    if checkinType == "IN":
        return True
    return False

@frappe.whitelist()
def get_checkin(employee,company):
    today = nowdate()
    checkin_for_the_day = frappe.db.sql("""
                                        SELECT name, time , log_type
                                        from `tabEmployee Checkin`
                                        where date(time) BETWEEN date(%(today)s) AND date(%(today)s)
                                        AND log_type="IN"
                                        AND employee =%(employee)s
                                        order by time asc
                                        """,
                                        {"today":today,"employee":employee},as_dict=1)
    checkout_for_the_day = frappe.db.sql("""
                                        SELECT name, time , log_type
                                        from `tabEmployee Checkin`
                                        where date(time) BETWEEN date(%(today)s) AND date(%(today)s)
                                        AND log_type="OUT"
                                        AND employee =%(employee)s
                                        order by time asc
                                        """,
                                        {"today":today,"employee":employee},as_dict=1)
    filters = frappe._dict({
                                'month': frappe.utils.get_datetime().month,
                                'year': frappe.utils.get_datetime().year,
                                'company': company,
                                'summarized_view': 1
                            })
    print(filters)
    _attendance_summary = get_attendance_status_for_summarized_view(employee, filters, [])
    if _attendance_summary:
        attendance_summary = {k.capitalize().replace('_', ' '): v for k, v in _attendance_summary.items()}
    else:
        attendance_summary = {
                                'Total Present': 0.0,
                                'Total Leaves': 0.0,
                                'Total Absent': 0.0,
                                'Total Holidays': 0.0,
                                'Unmarked Days': 0.0
                            }
    attendance_keys = []
    attendance_values = []
    for key in attendance_summary:
        attendance_keys.append(key)
        if attendance_summary[key] is None:
            attendance_summary[key] = 0
        attendance_values.append(attendance_summary[key])


    leave_details = get_leave_details(employee,frappe.utils.nowdate())
    leave_details_list= []
    for row in leave_details['leave_allocation']:
        leave_details_dict = frappe._dict({})
        leave_details_dict.name = row
        for key,value in leave_details['leave_allocation'][row].items():
            leave_details_dict[key]=value
        leave_details_dict['pending_of_total'] = str(leave_details['leave_allocation'][row].get('remaining_leaves')) + "/" + str(leave_details['leave_allocation'][row].get('total_leaves'))
        leave_details_list.append(leave_details_dict)
        leave_details_dict['pending_of_total_percent'] = 100-flt((leave_details['leave_allocation'][row].get('remaining_leaves') / leave_details['leave_allocation'][row].get('total_leaves')) * 100,2)
    if leave_details_list == []:
        leaves_allocated = False
        leave_details_error = "No Leaves Allocated"
    else:
        leave_details_error = "Leaves Allocated"
        leaves_allocated = True
    check_in_out = {
                        "checkin":checkin_for_the_day,
                        "checkout":checkout_for_the_day,
                        "checkin_count":len(checkin_for_the_day),
                        "checkout_count":len(checkout_for_the_day),
                        "checkin_status": last_checkin_type(employee,company),
                        "attendance_summary":attendance_summary,
                        "attendance_keys":attendance_keys,
                        "attendance_values":attendance_values,
                        "leave_details":leave_details_list,
                        "leaves_allocated":leaves_allocated,
                        "leave_details_error":leave_details_error
                        }
    return check_in_out

@frappe.whitelist()
def get_specific_leave_details(employee,leave_type):
    leave_details = get_leave_details(employee,frappe.utils.nowdate())
    if leave_type in leave_details['leave_allocation'].keys():
        for row in leave_details['leave_allocation']:
            if leave_type == row:
                leave_details_dict = frappe._dict({})
                leave_details_dict.name = row
                for key,value in leave_details['leave_allocation'][row].items():
                    leave_details_dict[key]=value
                leave_details_dict['pending_of_total'] = str(leave_details['leave_allocation'][row].get('remaining_leaves')) + "/" + str(leave_details['leave_allocation'][row].get('total_leaves'))
                leave_details_dict['pending_of_total_percent'] = 100-flt((leave_details['leave_allocation'][row].get('remaining_leaves') / leave_details['leave_allocation'][row].get('total_leaves')) * 100,2)
        leave_details_dict['leave_approver'] = leave_details.get('leave_approver')
        return leave_details_dict
    else:
        return {
                    'name': 'N/A',
                    'total_leaves': 0.0,
                    'expired_leaves': 0,
                    'leaves_taken': 0.0,
                    'leaves_pending_approval': 0.0,
                    'remaining_leaves': 0.0,
                    'pending_of_total': '0.0/0.0',
                    'pending_of_total_percent': 0.0,
                    'leave_approver':''
                }


@frappe.whitelist()
def get_employee_with_birthday_this_month():
    conditions = ""
    month = frappe.utils.now_datetime().month
    conditions += " and month(date_of_birth) = '%s'" % month
    birthday_persons = frappe.db.sql("""select name, employee_name, date_of_birth
                                     from tabEmployee
                                     where status = 'Active' %s
                                     order by date_of_birth DESC""" % conditions, as_dict=True)
    def get_day(data):
        print(data)
        data['day'] = data['date_of_birth'].strftime('%d-%m')
    list(map(get_day,birthday_persons))
    return birthday_persons

@frappe.whitelist()
def get_employee_on_leave_this_month(department):
    month_first_date = get_first_day(nowdate())
    leave_info = frappe.db.sql('''select employee_name, from_date, to_date, half_day
                  from `tabLeave Application`
                  where docstatus=1
                  and  status='Approved'
                  and from_date >=%(from_date)s
                  order by from_date asc
                  ''',
                  {'from_date':month_first_date},
                  as_dict=1
                  )
    def get_day(data):
        data['from'] = data['from_date'].strftime('%d-%m')
        data['to'] = data['to_date'].strftime('%d-%m')
    list(map(get_day,leave_info))
    absent_today = frappe.db.get_all("Attendance",filters={'department' : department,'status':"Absent",'attendance_date':frappe.utils.get_datetime().date()},fields=['employee_name'])
    employee = get_active_employees()
    for emp in employee:
        if frappe.db.count('Attendance',filters={'department' : department,'employee':emp.name,'attendance_date':frappe.utils.get_datetime().date()}) == 0:
            absent_today.append({'employee_name':emp.employee_name,})
    return leave_info, absent_today

def on_login():
    # frappe.msgprint(_(frappe.session.user))
    # frappe.local.flags.redirect_location = "/ess/"
    # frappe.local.response["location"] =  frappe.utils.get_url("/ess/")
    # frappe.msgprint(_(frappe.session.user))
    if frappe.session.user:
        frappe.msgprint(_(frappe.session.user))
        employee_docname = frappe.db.exists(
            {'doctype': 'Employee', 'user_id': frappe.session.user})
        if employee_docname:
            # frappe.db.exists returns a tuple of a tuple
            emp = frappe.get_doc('Employee', employee_docname[0][0])
            frappe.msgprint(_(emp.employee))
    #         frappe.local.flags.redirect_location = "/ess/"
    #         raise frappe.Redirect
    # else:
    #     frappe.msgprint("Couldn't Get your name")

@frappe.whitelist()
def get_approval_doc():
    approvals = []
    leave_applications = len(frappe.db.get_all("Leave Application",filters={'leave_approver':frappe.session.user,'status':'Open'}))
    todo = len(frappe.db.get_all("ToDo",filters={'owner':frappe.session.user,'status':'Open'}))
    claim = len(frappe.db.get_all("Expense Claim",filters={'expense_approver':frappe.session.user,'status':'Draft'}))
    travel_request = len(frappe.db.get_all("Travel Request",filters={'approver':frappe.session.user,'workflow_state':'Draft'}))
    attendance = len(frappe.db.get_all("Attendance",filters={'attendance_approver':frappe.session.user,'workflow_state':'Draft'}))
    appraisal = len(frappe.db.get_all("Appraisal",filters={'appraiser_approver':frappe.session.user,'workflow_state':'Pending Self Review'}))
    appraisal_confirmation = len(frappe.db.get_all("Appraisal",filters={'appraiser_approver':frappe.session.user,'workflow_state':'Pending Self Review'}))
    return {
            "Leave Application":leave_applications,
            "ToDo":todo,
            "Expense Claim":claim,
            "Travel Request":travel_request,
            'Attendance':attendance,
            "Appraisal":appraisal
            }

@frappe.whitelist()
def get_hr_admin_data():
    head_count = frappe.db.count('Employee',{"status":"Active"})
    new_joiners =frappe.db.count('Job Applicant',{"status":"Accepted"})
    exits = frappe.db.sql('''select count(*) as count from `tabEmployee Separation` where boarding_status in ("Pending","In Process")''',as_dict=True)[0]['count'] #frappe.db.count('Employee Separation',{"status":["in",["Pending","In Process"]]})
    present = frappe.db.count('Attendance',{"status":"Present","attendance_date":frappe.utils.get_datetime().date()})
    on_leave = frappe.db.count('Attendance',{"status":"On Leave","attendance_date":frappe.utils.get_datetime().date()})
    on_duty = frappe.db.count('Attendance',{"status":"Work From Home","attendance_date":frappe.utils.get_datetime().date()})
    return {
                "head_count" : head_count,
                "new_joiners" : new_joiners,
                "exits" : exits,
                "present" : present,
                "on_leave" : on_leave,
                "on_duty" : on_duty
            }


@frappe.whitelist()
def get_presenty(department):
    members_present_toady = frappe.get_all('Attendance',filters={'attendance_date':nowdate(),'workflow_state':'Approved','status':['in',['Present','Work From Home']],'department': department},fields=['employee_name'])
    x, members_absent_today = get_employee_on_leave_this_month(department)
    members_on_duty = frappe.get_all('Attendance',filters={'attendance_date':nowdate(),'workflow_state':'Approved','status':'On Duty (OD)','department' :department},fields=['employee_name'])
    return {
        "members_present_toady":members_present_toady,
        "members_absent_today":members_absent_today,
        "members_on_duty":members_on_duty,
        }

@frappe.whitelist()
def getDoctypeMeta(doctype):
    doc_fields = []
    doc_meta = frappe.get_meta(doctype)
    for field in doc_meta.fields:
        if field.as_dict()['fieldtype'] in ["Select","Data","Link"]:
            doc_fields.append({"fieldname":field.as_dict()['fieldname']})
    return doc_fields

@frappe.whitelist()
def get_sales_team_under_manager(manager):
    frappe.db.get_all("Employee")

@frappe.whitelist()
def update_employee(**kwargs):
    from frappe.api import get_request_form_data
    data =get_request_form_data()
    frappe.log_error("Api call to update employee",data)
    employee_meta = frappe.get_meta("Employee")

    for key, value in data.items():
        frappe.log_error(key,value)
        field = employee_meta.get_field(key)
        if field and value:
            frappe.db.set_value("Employee",data['employee'],key,value)
            frappe.db.commit()

@frappe.whitelist()
def update_doctype(doctype,docname,**kwargs):
    from frappe.api import get_request_form_data
    data =get_request_form_data()
    frappe.log_error("Api call to update document",data)
    doctype_meta = frappe.get_meta(doctype)

    for key, value in data.items():
        frappe.log_error(key,value)
        field = doctype_meta.get_field(key)
        if field and value:
            if field.fieldtype == "Check":
                if value == "true":
                    value = True
                else:
                    value = False
            print(value)
            frappe.db.set_value(doctype,docname,key,value)
            frappe.db.commit()
    
    frappe.response["data"] = frappe.get_doc(doctype,docname).as_dict()
    # return frappe.get_doc(doctype,docname).as_dict()
#     doc = frappe.get_doc("Employee", "101945", for_update=True)
#     if "flags" in data:
#         del data["flags"]

#     # Not checking permissions here because it's checked in doc.save
#     doc.update(data)
#     doc.save()
# # if isinstance(arg_json,str):
    #     args = json.loads(arg_json)
    # else:
    #     args = arg_json
    # if isinstance(args,dict):
    # for key, value in kwargs.items():
    #     print(f"{key}={value}")
    #     frappe.error_log(str(key),str(value))
    # else:
    #     frappe.error_log("Api call to update employee",str(args)

@frappe.whitelist()
def get_pdf(doctype,docname,no_letterhead = 0,pformat=None):
    if not pformat:
        pformat = "Standard"
    return "frappe.utils.print_format.download_pdf?doctype="+ doctype + "&name=" + "docname" + "&format=" + pformat + "&no_letterhead=0 &letterhead=Metaedge&settings=%7B%7D&_lang=en "

@frappe.whitelist()
def get_print(doctype,docname):
    return frappe.get_print(doctype,docname)

@frappe.whitelist()
def get_doc_attachment(doctype,docname):
    from frappe.desk.form.load import get_attachments
    attached_pdf = get_attachments(doctype,docname)
    file_url, html = '', ''
    if attached_pdf:
        file_url= "https://hr.metaedgeservices.com"+attached_pdf[0].get('file_url')
    html = download_pdf(doctype,docname)
    return {"file_url":file_url,"html":html}

@frappe.whitelist()
def createLeaveApplication(**kwargs):
    from frappe.api import get_request_form_data
    data =get_request_form_data()
    frappe.log_error("Api call to update employee",data)
    frappe.log_error("User",frappe.session.user)
    la_meta = frappe.get_meta("Leave Application")
    la_doc = frappe._dict({})
    
    for key, value in data.items():
        frappe.log_error(key,value)
        field = la_meta.get_field(key)
        if field and value:
            if field.fieldtype == "Date":
                value = frappe.utils.get_datetime(value)
            la_doc.setdefault(key, value)
    la_doc.doctype = "Leave Application"
    try:
        leave_application = frappe.get_doc(la_doc).insert()
        frappe.response["message"] = {
            "success_key":True,
            "message":leave_application.name
        }
    except Exception as e:
        frappe.response["message"] = {
                "success_key":False,
                "message":e
            }

@frappe.whitelist()
def get_claims(employee=None):
    employee_docname = frappe.db.get_value("Employee", {"user_id": frappe.session.user})
    if employee_docname:
        employee = frappe.get_doc("Employee", employee_docname).name
    data = run("Unpaid Expense Claim",filters=frappe._dict({'employee':employee}))['result']
    if not data:
        data = [{'employee': employee,
                'employee_name': employee,
                'sanctioned_amount': 0.0,
                'paid_amount': 0.0,
                'outstanding_amount': 0.0}]
    frappe.response["message"] = {
                "success_key":True,
                "message":data,
                "employee":employee
            }

@frappe.whitelist()
def get_e_onboarding_doc(employee):
    if not frappe.db.exists("E Onboarding",employee):
        frappe.log_error(title = "E Onboarding",message="Creating New")
        eonboarding_doc = frappe.new_doc("E Onboarding")
        eonboarding_doc.employee = employee
        eonboarding_doc.insert()
        frappe.db.commit()
        doc = eonboarding_doc
    else:
        doc = frappe.get_doc("E Onboarding",employee)
        doc_dict = doc.as_dict()
    create_doc_dict(doc_dict)
    frappe.log_error(employee)
    frappe.response["status"]="200"
    frappe.response["data"] = doc_dict

@frappe.whitelist()
def get_doc(doctype,docname):
    if not frappe.db.exists(doctype,docname):
        frappe.log_error(title = doctype,message="Creating New")
        _doc = frappe.new_doc(doctype)
        _doc.docname = docname
        _doc.insert()
        frappe.db.commit()
        doc = _doc
    else:
        doc = frappe.get_doc(doctype,docname)
        doc_dict = doc.as_dict()
    create_doc_dict(doc_dict)
    frappe.log_error(docname)
    frappe.response["status"]="200"
    frappe.response["data"] = doc_dict
    frappe.log_error(title = "E Onboarding Error",message=frappe.response)

def create_doc_dict(doc_dict):
    for key, value in doc_dict.items():
        if value is None:
            doc_dict[key]=''

@frappe.whitelist()
def create_child_doc_ee(**kwargs):
    from frappe.api import get_request_form_data
    data =get_request_form_data()
    frappe.log_error("Api call to update employee",data)
    frappe.log_error("User",frappe.session.user)
    la_meta = frappe.get_meta("Employee Education")
    la_doc = frappe._dict({})
    la_doc.parentfield = data.get("parentfield")
    la_doc.parenttype = data.get("parenttype")
    la_doc.parent = data.get("parent")
    for key, value in data.items():
        frappe.log_error(key,value)
        field = la_meta.get_field(key)
        if field and value:
            if field.fieldtype == "Date":
                value = frappe.utils.get_datetime(value)
            la_doc.setdefault(key, value)
    la_doc.doctype = "Employee Education"
    try:
        leave_application = frappe.get_doc(la_doc).insert()
        frappe.response["message"] = {
            "success_key":True,
            "message":leave_application.name
        }
    except Exception as e:
        frappe.response["message"] = {
                "success_key":False,
                "message":e
            }

@frappe.whitelist()
def create_child_doc_ewh(**kwargs):
    from frappe.api import get_request_form_data
    data =get_request_form_data()
    frappe.log_error("Api call to Employee External Work History",data)
    frappe.log_error("User",frappe.session.user)
    la_meta = frappe.get_meta("Employee External Work History")
    la_doc = frappe._dict({})
    la_doc.parentfield = data.get("parentfield")
    la_doc.parenttype = data.get("parenttype")
    la_doc.parent = data.get("parent")
    for key, value in data.items():
        frappe.log_error(key,value)
        field = la_meta.get_field(key)
        if field and value:
            if field.fieldtype == "Date":
                value = frappe.utils.get_datetime(value)
            la_doc.setdefault(key, value)
    la_doc.doctype = "Employee External Work History"
    try:
        leave_application = frappe.get_doc(la_doc).insert()
        frappe.response["message"] = {
            "success_key":True,
            "message":leave_application.name
        }
    except Exception as e:
        frappe.response["message"] = {
                "success_key":False,
                "message":e
            }

@frappe.whitelist()
def get_child_table(doctype,parent):
    message = frappe.db.get_all(doctype,filters={'parent':parent},fields=['*'])
    frappe.response["message"] = message

@frappe.whitelist()
def getDocList(doctype, filters=None, fields=None, order_by=None, group_by=None, start=None, page_length=None):
    frappe.log_error("doclist fields",fields)
    message = frappe.db.get_list(doctype,
                                filters=filters,
                                fields=fields,
                                order_by=order_by,
                                group_by=group_by,
                                start=start,
                                page_length=page_length,
                                as_list=False
                            )
    count = len(message)
    frappe.response["message"] = message
    frappe.response["count"] = count

@frappe.whitelist()
def getSalarySlipList(employee, fields=None, order_by=None, group_by=None, start=None, page_length=None):
    message = frappe.db.get_list("Salary Slip",
                                filters={"employee":employee},
                                fields=fields,
                                order_by=order_by,
                                group_by=group_by,
                                start=start,
                                page_length=page_length,
                                as_list=False
                            )
    count = len(message)
    hasData = True
    if count == 0:
        hasData = False
    frappe.response["message"] = message
    frappe.response["count"] = count
    frappe.response["hasData"] = hasData
    
@frappe.whitelist()
def getLeaveApplicationList(employee, order_by=None, group_by=None, start=None, page_length=None):
    message = frappe.db.get_list("Leave Application",
                                filters={"employee":employee},
                                fields=['*'],
                                order_by=order_by,
                                group_by=group_by,
                                start=start,
                                page_length=page_length,
                                as_list=False
                            )
    count = len(message)
    hasData = True
    if count == 0:
        hasData = False
    frappe.response["message"] = message
    frappe.response["count"] = count
    frappe.response["hasData"] = hasData
    
@frappe.whitelist()
def getExpenseClaimList(employee, fields=None, order_by=None, group_by=None, start=None, page_length=None):
    message = frappe.db.get_list("Expense Claim",
                                filters={"employee":employee},
                                fields=['*'],
                                order_by=order_by,
                                group_by=group_by,
                                start=start,
                                page_length=page_length,
                                as_list=False
                            )
    count = len(message)
    hasData = True
    if count == 0:
        hasData = False
    frappe.response["message"] = message
    frappe.response["count"] = count
    frappe.response["hasData"] = hasData

@frappe.whitelist()
def getDocumentList(doctype,filters=None, fields=None, order_by=None, group_by=None, start=None, page_length=None):
    message = frappe.db.get_list(doctype,
                                filters=filters,
                                fields=fields,
                                order_by=order_by,
                                group_by=group_by,
                                start=start,
                                page_length=page_length,
                                as_list=False
                            )
    count = len(message)
    hasData = True
    if count == 0:
        hasData = False
    frappe.response["message"] = message
    frappe.response["count"] = count
    frappe.response["hasData"] = hasData

@frappe.whitelist()
def get_specific_doc(doctype,docname):
    message = frappe.get_doc(doctype,docname)
    frappe.response["message"] = message.as_dict()
    frappe.response["success"] = True
    
@frappe.whitelist()
def uploadFile(image):
    frappe.log_error(title="File Upload",message="File upload called")
    frappe.log_error(title="File Upload",message=image)
    frappe.response['status']=True

@frappe.whitelist()
def create_expense_claim(**kwargs):
    from frappe.api import get_request_form_data
    data =get_request_form_data()
    frappe.log_error(title="Creating Expense",message=data)
    if not data.get('company'):
        frappe.response["message"]="Please Set Company"
        frappe.response["status"]=False
        pass
    company = data.get('company')
    expense_type = data.get('type')
    account = ''
    account_ = frappe.db.get_all("Expense Claim Account",filters={"parent":data.get('type'),"parentfield":"accounts","parenttype":"Expense Claim Type","company":company},pluck="default_account")
    if not account_:
        frappe.response["message"]="Account not set in Expense Claim Type"
        frappe.response["status"]=False
        pass
    else:
        account = account_[0]
    currency, cost_center = frappe.db.get_value(
        "Company", company, ["default_currency", "cost_center"]
    )
    expense_claim = {
        "doctype": "Expense Claim",
        "employee": data.get('employee'),
        "grade":data.get('grade'),
        "payable_account": "Creditors - MSPL",
        "approval_status": "Draft",
        "company": company,
        "currency": currency,
        "expenses": [
            {
                "expense_type": data.get('type'),
                "default_account": account,
                "currency": currency,
                "amount":data.get('amount'),
                "sanctioned_amount": 0.0,
                "cost_center": cost_center,
                "description":data.get('description')
            }
        ],
    }
    try:
        expense_claim_doc = frappe.get_doc(expense_claim).insert()
        frappe.response["message"]=expense_claim_doc.name
        frappe.response["status"]=True
    except:
        frappe.log_error(title="Expense Claim Error",message=frappe.get_traceback())
        frappe.response["message"]="Some Error Occoured"
        frappe.response["status"]=False