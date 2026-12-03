import { useLocalSearchParams } from "expo-router";
import { MoreScreen } from "@/features/search/components/MoreScreen";
import NotFoundScreen from "../+not-found";
export default function MorePageRoute() {
  const { page } = useLocalSearchParams<{ page: string }>();
  if (page !== "settings" && page !== "history" && page !== "privacy") return <NotFoundScreen />;
  return <MoreScreen key={page} page={page} />;
}
