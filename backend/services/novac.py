import os
import httpx

def _get_headers() -> dict:
    api_key = os.getenv("NOVAC_TEST_API_KEY")
    if not api_key:
        raise RuntimeError("NOVAC_TEST_API_KEY is missing from environment variables")
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

async def create_virtual_acct(body: dict):
    """
    Create a virtual account for a user.
    """
    try:
        url = "https://api.novacpayment.com/api/v1/virtual-account"  # Use the API key from the .env file
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                url,
                json=body,
                headers=_get_headers(),
            )
        if response.status_code == 200 or response.status_code == 201:
            print("Virtual account created successfully.")
            return response.json().get("data", {}).get("accountNumber")
        else:
            print(
                f"Failed to create virtual account. Status code: {response.status_code}, Response: {response.text}"
            )
            raise ValueError(
                f"Novac API error ({response.status_code}): {response.text}"
            )
    except Exception as e:
        print(f"Error creating virtual account: {e}")
        raise ValueError({"error": str(e)})

    # Implementation for creating a virtual account goes here


async def initiate_payout(payload: dict):
    """
    Initiate a payout to a user's account.
    """
    try:

        url = "https://api.novacpayment.com/api/v1/transfers"

        headers = _get_headers()
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=payload, headers=headers)

        if response.status_code == 200 or response.status_code == 201:
            print("Payout initiated successfully.")
            return response.json().get("data", {})

        else:
            print(
                f"Failed to initiate payout. Status code: {response.status_code}, Response: {response.text}"
            )
            raise ValueError(
                f"Novac API error ({response.status_code}): {response.text}"
            )
    except Exception as e:
        print(f"Error initiating payout: {e}")
        raise ValueError({"error": str(e)})


async def verify_settlement_account(bank_details: dict):
    try:
        url = "https://api.novacpayment.com/api/v1/banks/account/verify"
        headers = _get_headers()

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=bank_details, headers=headers)

            if response.status_code == 200 or response.status_code == 201:
                print("Settlement account verified successfully.")
                return response.json().get("data", {})

            else:
                print(
                    f"Failed to verify settlement account. Status code: {response.status_code}, Response: {response.text}"
                )
                raise ValueError(
                    f"Novac API error ({response.status_code}): {response.text}"
                )
    except Exception as e:
        print(f"Error verifying settlement account: {e}")
        raise ValueError({"error": str(e)})


async def verify_transaction(transaction_id: str):
    try:
        url = f"https://api.novacpayment.com/api/v1/checkout/{transaction_id}/verify"

        headers = _get_headers()

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, headers=headers)

            if response.status_code == 200:
                print("transaction verified successfully.")
                return response.json().get("data", {})

            else:
                print(
                    f"Failed to verify transaction. Status code: {response.status_code}, Response: {response.text}"
                )
                raise ValueError(
                    f"Novac API error ({response.status_code}): {response.text}"
                )

    except Exception as e:
        print(f"Error verifying transaction: {e}")
        raise ValueError({"error": str(e)})
