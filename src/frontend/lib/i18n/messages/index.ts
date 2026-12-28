import type { Locale } from "../index";
import { en } from "./en";
import { kk } from "./kk";
import { ru } from "./ru";
import type { Shape } from "./types";

export type Messages = Shape<typeof en>;

export const MESSAGES: Record<Locale, Messages> = { en, ru, kk };
