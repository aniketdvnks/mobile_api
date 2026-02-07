import frappe
from erpnext.e_commerce.doctype.item_review.item_review import get_customer
import json, ast
from frappe.contacts.doctype.address.address import *
from erpnext.utilities.product import get_price

@frappe.whitelist()
def get_customer_from_user():
    hasData = False
    customer = get_customer()
    if customer:
        hasData = True
    preferred_address = get_preferred_address("Customer", customer)
    address_doc = frappe.get_doc("Address", preferred_address)
    message = {
        "customer":customer,
        "address_name":preferred_address,
        "address_doc":address_doc
    }
    frappe.response["message"] = message
    frappe.response["hasData"] = hasData

def get_item_price_for_customer(website_item):
    item_code = frappe.db.get_value("Website Item",website_item,'item_code')
    price_list = frappe.db.get_singles_value('E Commerce Settings','price_list')
    customer = get_customer_from_user()
    customer_group = frappe.db.get_value('Customer',customer,'customer_group')

    if customer:
        customer_price_list = frappe.db.get_value("Customer",customer,"default_price_list")
        if customer_price_list:
            price_list = customer_price_list

    if not customer and customer_group:
        customer_group_price_list = frappe.db.get_value("Customer Group",customer_group,"default_price_list")
        if customer_group_price_list:
            price_list = customer_group_price_list

    price_list_rate_array = frappe.db.get_all("Item Price",filters={"price_list":price_list,"item_code":item_code},fields=["price_list_rate"])
    if price_list_rate_array:
        return price_list_rate_array[0]['price_list_rate']
    else:
        return 0.0

@frappe.whitelist()
def getItems(customer, fields=None, order_by=None, group_by=None, start=None, page_length=None):
    if not isinstance(fields,list):
        fields = eval(fields)
    fields.append('item_code')
    message = frappe.db.get_list("Website Item",
                                fields=fields,
                                order_by=order_by,
                                group_by=group_by,
                                start=start,
                                page_length=page_length,
                                as_list=False
                            )
    for row in message:
        row.price = get_item_price_for_customer(row['item_code'])
        
    count = len(message)
    hasData = True
    if count == 0:
        hasData = False
    frappe.response["message"] = message
    frappe.response["count"] = count
    frappe.response["hasData"] = hasData

@frappe.whitelist()
def create_quotation():
    return request_for_quotation
