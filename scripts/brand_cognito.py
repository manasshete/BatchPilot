"""Apply BatchPilot branding to a deployed Cognito sign-in domain."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

import boto3

ROOT = Path(__file__).resolve().parent


def brand(settings):
    components = settings["components"]
    classes = settings["componentClasses"]
    components["form"]["borderRadius"] = 16
    components["form"]["lightMode"].update(backgroundColor="ffffffff", borderColor="d9e2dcff")
    components["form"]["logo"].update(enabled=True, location="CENTER", position="TOP", formInclusion="IN")
    components["pageBackground"]["lightMode"]["color"] = "f4f8f4ff"
    components["pageBackground"]["image"]["enabled"] = True
    components["pageText"]["lightMode"].update(
        bodyColor="26323cff", headingColor="18212bff", descriptionColor="586273ff",
    )
    primary = components["primaryButton"]["lightMode"]
    for state, color in (("defaults", "c8f470ff"), ("hover", "b9ea5cff"), ("active", "a8da4fff")):
        primary[state].update(backgroundColor=color, textColor="182412ff")
    classes["buttons"]["borderRadius"] = 10
    classes["input"]["borderRadius"] = 10
    classes["input"]["lightMode"]["defaults"].update(backgroundColor="ffffffff", borderColor="788a80ff")
    classes["input"]["lightMode"]["placeholderColor"] = "586273ff"
    classes["focusState"]["lightMode"]["borderColor"] = "547b2eff"
    classes["link"]["lightMode"]["defaults"]["textColor"] = "38561fff"
    classes["link"]["lightMode"]["hover"]["textColor"] = "263d12ff"
    classes["inputLabel"]["lightMode"]["textColor"] = "26323cff"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile")
    parser.add_argument("--region", default="ap-southeast-2")
    parser.add_argument("--stack", default="batchpilot")
    args = parser.parse_args()
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    stack = session.client("cloudformation").describe_stacks(StackName=args.stack)["Stacks"][0]
    outputs = {item["OutputKey"]: item["OutputValue"] for item in stack["Outputs"]}
    cognito = session.client("cognito-idp")
    pool = outputs["UserPoolId"]
    client = outputs["CognitoClientId"]
    domain = urlsplit(outputs["CognitoDomain"]).hostname.split(".")[0]

    try:
        style = cognito.describe_managed_login_branding_by_client(
            UserPoolId=pool, ClientId=client, ReturnMergedResources=True,
        )["ManagedLoginBranding"]
    except cognito.exceptions.ResourceNotFoundException:
        style_id = cognito.create_managed_login_branding(
            UserPoolId=pool, ClientId=client, UseCognitoProvidedValues=True,
        )["ManagedLoginBranding"]["ManagedLoginBrandingId"]
        style = cognito.describe_managed_login_branding(
            UserPoolId=pool, ManagedLoginBrandingId=style_id, ReturnMergedResources=True,
        )["ManagedLoginBranding"]

    settings = style["Settings"]
    brand(settings)
    cognito.update_managed_login_branding(
        UserPoolId=pool, ManagedLoginBrandingId=style["ManagedLoginBrandingId"],
        UseCognitoProvidedValues=False, Settings=settings,
        Assets=[
            {"Category": category, "ColorMode": "LIGHT", "Extension": "PNG", "Bytes": (ROOT / filename).read_bytes()}
            for category, filename in (("FORM_LOGO", "cognito-lockup.png"), ("PAGE_BACKGROUND", "cognito-background.png"))
        ],
    )
    active_domain = cognito.describe_user_pool_domain(Domain=domain)["DomainDescription"]
    if active_domain.get("ManagedLoginVersion") != 2:
        cognito.update_user_pool_domain(UserPoolId=pool, Domain=domain, ManagedLoginVersion=2)
    print(f"BatchPilot Managed Login branding applied to {outputs['CognitoDomain']}.")


if __name__ == "__main__":
    main()
