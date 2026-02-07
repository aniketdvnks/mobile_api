import frappe
import requests

@frappe.whitelist()
def get_file(doctype,docname,print_format,token):
    url = f"https://hr.metaedgeservices.com/api/method/frappe.utils.print_format.download_pdf?doctype={doctype}&name={docname}&format={print_format}&no_letterhead=0"
    header = {"Authorization": "token {}".format(token)}
    res = requests.get(url, headers=header, verify=False)
    # print(res)
    with open(f'{doctype}-{docname}-{print_format}.pdf', 'wb') as f:
        f.write(res.content)