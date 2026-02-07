import frappe
from frappe import auth
from erpnext import get_default_company

@frappe.whitelist( allow_guest=True )
def get_keys(usr,pwd):
    try:
        login_manager = frappe.auth.LoginManager()
        login_manager.authenticate(user=usr, pwd=pwd)
        login_manager.post_login()
    except frappe.exceptions.AuthenticationError:
        frappe.clear_messages()
        frappe.local.response["message"] = {
            "success_key":False,
            "message":"Authentication Error!"
        }

        return
    
@frappe.whitelist( allow_guest=True )
def login(usr, pwd):
    try:
        login_manager = frappe.auth.LoginManager()
        login_manager.authenticate(user=usr, pwd=pwd)
        login_manager.post_login()
        api_generate = custom_generate_keys(frappe.session.user)
        # user = frappe.get_doc('User', frappe.session.user)
        # frappe.error_log("Api Key",api_generate)
        frappe.response["message"] = {
            "success_key":True,
            "message":"Authentication success",
            "sid":frappe.session.sid,
            "api_key":frappe.db.get_value("User",frappe.session.user,"api_key"),
            "api_secret":api_generate,
            "username":user.username,
            "email":user.email,
            "company":get_default_company(usr),
            "employee":_get_employee_from_user(usr)
        }
    except frappe.exceptions.AuthenticationError:
        frappe.clear_messages()
        frappe.local.response["message"] = {
            "success_key":False,
            "message":"Authentication Error!"
        }

        return


def custom_generate_keys(user):
    user_details = frappe.get_doc('User', user)
    api_secret = frappe.generate_hash(length=15)

    if not user_details.api_key:
        api_key = frappe.generate_hash(length=15)
        frappe.db.set_value("User",user,"api_key",api_key)
        # user_details.api_key = api_key
    # frappe.set_user("Administrator")
    # user_details.api_secret = api_secret
    # user_details.save()
    frappe.db.set_value("User",user,"api_secret",api_secret)
    frappe.db.commit()
    frappe.set_user(user)

    return api_secret

@frappe.whitelist()
def logout(usr):
    try:
        login_manager = frappe.auth.LoginManager()
        login_manager.logout(user=usr)
        login_manager.clear_cookies()
        frappe.local.response["message"] = {
            "success_key":True,
            "message":"Logout Success!"
        }
    except frappe.exceptions.AuthenticationError:
        frappe.clear_messages()
        frappe.local.response["message"] = {
            "success_key":False,
            "message":"Logout Error!"
        }

        return

def _get_employee_from_user(user):
	employee_docname = frappe.db.get_value("Employee", {"user_id": user})
	if employee_docname:
		return frappe.get_doc("Employee", employee_docname)
	return None


@frappe.whitelist()
def getItem():
    return frappe.db.get_all("Item",{},['item_code','item_group','item_name'])

@frappe.whitelist()
def getOutstatnding():
    return {'count':1,'total':1}