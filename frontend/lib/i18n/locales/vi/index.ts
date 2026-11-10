import { common } from "./common";
import { auth } from "./auth";
import { app } from "./app";
import { dashboard } from "./dashboard";
import { reports } from "./reports";
import { finance } from "./finance";
import { debts } from "./debts";
import { members } from "./members";
import { transactions } from "./transactions";
import { notifications } from "./notifications";
import { recurring } from "./recurring";
import { settings } from "./settings";
import { cashout } from "./cashout";
import { copilot } from "./copilot";
import { home } from "./home";
import { landing } from "./landing";
import { profile } from "./profile";
import { quickaction } from "./quickaction";
import { transfer } from "./transfer";
import { guide } from "./guide";
import { settlement } from "./settlement";
import { share } from "./share";
import { events } from "./events";
import { telegramLink } from "./telegram-link";
import { activity } from "./activity";
import { Dictionary } from "../../types";

export const viMessages: Dictionary = {
  ...common,
  ...auth,
  ...app,
  ...dashboard,
  ...reports,
  ...finance,
  ...debts,
  ...members,
  ...transactions,
  ...notifications,
  ...recurring,
  ...settings,
  ...cashout,
  ...copilot,
  ...home,
  ...landing,
  ...profile,
  ...quickaction,
  ...transfer,
  ...guide,
  ...settlement,
  ...share,
  ...events,
  ...telegramLink,
  ...activity,
};
