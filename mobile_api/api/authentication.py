import frappe
from frappe.core.doctype.user.user import generate_keys
from erpnext import get_default_company


@frappe.whitelist(allow_guest=True)
def login(**kwargs):
    try:
        usr, pwd, cmd = frappe.form_dict.values()
        print(usr, pwd, cmd)
        auth = frappe.auth.LoginManager()
        auth.authenticate(user=usr, pwd=pwd)
        auth.post_login()
        msg={
        'status_code':200,
        'text':frappe.local.response.message,
        'user': frappe.session.user,
        'status':True,
        "company":get_default_company(usr),
        }
        user = frappe.get_doc('User', frappe.session.user)
        if(user.api_key and user.api_secret):
            msg['token'] = f"{user.api_key}:{user.get_password('api_secret')}"
        else:
            generate_keys(user.name)
            user.reload()
            msg['token'] = f"{user.api_key}:{user.get_password('api_secret')}"
        
        employee_docname = frappe.db.get_value("Employee", {"user_id": frappe.session.user})
        if employee_docname:
            msg['employee'] = frappe.get_doc("Employee", employee_docname)
        return msg
    except frappe.exceptions.AuthenticationError:
        return {'status_code':401, 'text':frappe.local.response.message,'status':False}
    except Exception as e:
        return {'status_code':500, 'text':str(e),'status':False}
