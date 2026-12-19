import { AccountEntry } from "../account-entry";

export const metadata = { title: "Reset password | BatchPilot" };

export default function AccountPage() {
  return <AccountEntry mode="forgot-password" />;
}
