import type { Plural } from "../index";

/** The shape of a dictionary: every text is a string or a set of plural forms. */
export type Shape<T> = T extends Plural ? Plural : T extends string ? string : { [K in keyof T]: Shape<T[K]> };

/** Plural forms, typed as `Plural` so other languages may add `few` and `many`. */
export const pl = (forms: Plural): Plural => forms;
