/*
 * Rules for queries, from TanStack Query's own plugin.
 *
 * Its strict set forbids, among other faults, a query key that misses what the
 * function reads, and a key and function that are passed separately.
 */
import query from '@tanstack/eslint-plugin-query';

export const queries = {extends: [query.configs['flat/recommended-strict']]};
