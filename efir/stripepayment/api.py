import logging
import os
import time

import requests
from django.conf import settings
from django.shortcuts import get_object_or_404

from orders.models import Order

from .auth import get_oauth_token

logger = logging.getLogger(__name__)
from datetime import datetime

import requests
from django.http import JsonResponse


def track_shipment(request, shipment_number):
    url = "https://api-dev.dhl.com/ecs/ppl/myapi2/shipment"
    token = get_oauth_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {"Limit": 1, "Offset": 0, "ShipmentNumbers": [shipment_number]}

    try:
        response = requests.get(url, headers=headers, json=payload)
        response.raise_for_status()  # Raise an HTTPError on bad responses
        return JsonResponse(response.json())
    except requests.exceptions.RequestException as e:
        return JsonResponse({"error": str(e)}, status=500)


def get_today_date():
    return datetime.now().isoformat()


def order_trigger(request, batch_id, token, order_id):
    logging.info("function to create order is triggered")
    today_date = get_today_date()
    # order_id=331
    order = get_object_or_404(Order, id=order_id)
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    payload = {
        "orders": [
            {
                "orderType": "TransportOrder",  # Assuming TransportOrder for shipping
                "referenceId": order.etb_id,  # Unique reference ID
                "shipmentCount": "1",  # Number of shipments, assuming 1
                "email": "objednavky@efirthebrand.cz",  # Notification email
                "sendDate": today_date,  # Send date
                "productType": "BUSS",  # Product type: BUSS / IMPO
                "sender": {
                    "Name": "Ing. Valeriya Ageeva",
                    "Name2": "",  # Optional second name
                    "Street": "Příčná 1892/4",
                    "City": "Praha 1 - Nové Město",
                    "ZipCode": "11000",
                    "Country": "CZ",
                    "Contact": "Contact sender",
                    "Phone": "+420 774 363 883",
                    "Email": "objednavky@efirthebrand.cz",
                },
                "recipient": {
                    "Name": f"{order.first_name} {order.last_name}",
                    "Street": order.address,
                    "City": order.city,
                    "ZipCode": order.zipcode,
                    "Country": order.country,
                    "Contact": "Kontakt prijemce",
                    "Phone": order.number,
                    "Email": order.email,
                },
            }
        ]
    }

    order_url = f"{settings.API_BASE_URL}/order/batch"
    response = requests.post(order_url, headers=headers, json=payload)

    print("POST Request:")
    print("URL:", order_url)
    print("Headers:", headers)
    order_batch_url = response.headers.get("Location")
    order_batch_id = order_batch_url.split("/")[-1]

    print("Payload:", payload)
    print("Response status code:", response.status_code)
    print("Response headers:", response.headers)
    print("Response content:", response.content)
    print()
    time.sleep(5)
    # request get

    order_url_get = f"{settings.API_BASE_URL}/order/batch/{order_batch_id}"
    get_response = requests.get(order_url_get, headers=headers, json=payload)
    print("GET Request:")
    print("URL:", order_url_get)
    print("Headers:", headers)
    print("Response status code:", get_response.status_code)
    print("Response headers:", get_response.headers)
    print("Response content:", get_response.content)
    logging.info("order should be successfully created in PPL admin")

    return response


def create_package_label(payload, request, order_id):
    logging.info("function to create package is running")

    token = get_oauth_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    url = f"{settings.API_BASE_URL}/shipment/batch"
    response = requests.post(url, headers=headers, json=payload)

    print("this is response", response)
    print("Response status code:", response.status_code)
    print("Response content:", response.content)  # Log response content for debugging

    print("this is response", response)
    batch_url = response.headers.get("Location")
    print("this is batch url", batch_url)
    batch_id = batch_url.split("/")[-1]
    print(batch_id)

    try:
        response.raise_for_status()
    except requests.HTTPError as e:
        logging.error(f"Request failed: {response.status_code} {response.text}")
        raise e

    if response.status_code in (201, 200):
        data = response.json()
        print("this is data", data)
        try:
            shipment_number = data.get("shipmentNumber", [])
            print("this is shimpent number V1:", shipment_number)
        except Exception as e:
            print("exception", e)
        # order_trigger(request, batch_id, token, order_id)
        print("starting download pdf")
        download_pdf(batch_id, token, order_id)
        print("ending download pdf")

        return {"message": "Shipment batch created successfully", "batch_id": batch_id}


def package_trigger(request):
    """
    this is a debugging help function
    """

    payload = {
        "returnChannel": {"type": "Email", "address": "test@test.cz"},
        "labelSettings": {
            "format": "Pdf",
            "dpi": 300,
            "completeLabelSettings": {
                "isCompleteLabelRequested": True,
                "pageSize": "A4",
                "position": 1,
            },
        },
        "shipments": [
            {
                "referenceId": "Reference03",
                "productType": "CONN",
                "note": "Poznamka",
                "depot": "07",
                "shipmentSet": {"numberOfShipments": 1},
                "sender": {
                    "name": "Name sender",
                    "street": "Street sender 99",
                    "city": "Olomouc",
                    "zipCode": "77200",
                    "country": "CZ",
                    "contact": "Contact sender",
                    "phone": "+420777999888",
                    "email": "test@test.cz",
                },
                "recipient": {
                    "name": "Recipient Pepa",
                    "street": "Novoveská 1262/95",
                    "city": "Ostrava",
                    "zipCode": "70900",
                    "country": "DE",
                    "contact": "Kontakt prijemce",
                    "phone": "+420777888999",
                    "email": "test@test.cz",
                },
            }
        ],
    }

    return create_package_label(payload, request, order_id=382)


def download_pdf(batch_id, token, order_id):
    """
    Download a pdf calling an endpoint"""
    logger.info("starting a download of the PDF")
    order = get_object_or_404(Order, id=order_id)
    url = f"{settings.API_BASE_URL}/shipment/batch/{batch_id}/label"
    params = {"pageSize": "A4", "position": "1", "limit": "200", "offset": "0"}
    headers = {"Authorization": f"Bearer {token}"}

    time.sleep(5)
    response = requests.get(url, headers=headers, params=params)

    if response.status_code in (200, 201):
        try:
            data = response.json()
            print("Response JSON:", data)
        except Exception as e:
            print("Failed to parse JSON:", e)

        file_name = f"ppl_etiketa_{batch_id}.pdf"

        target_directory = os.path.join(settings.MEDIA_ROOT, "catalog", "ppl_labels")
        os.makedirs(target_directory, exist_ok=True)
        target_path = os.path.join(target_directory, file_name)

        with open(target_path, "wb") as pdf_file:
            pdf_file.write(response.content)

        try:
            order.label = file_name
            order.save(update_fields=["label"])
            logger.info("Order label field updated successfully.")
        except Exception as e:
            logger.info(f"Failed to update order label: {e}")
    else:
        logger.info(
            f"Error: Failed to download PDF, status code: {response.status_code}"
        )
        logger.info(response.text)
