/* Checks route definitions and subscriptions with TanStack Router's rules. */
import router from '@tanstack/eslint-plugin-router';

export const routes = {
  extends: [router.configs['flat/react-recommended-type-checked']],
  rules: {
    '@typescript-eslint/only-throw-error': [
      'error',
      {
        allow: [
          {
            from: 'package',
            package: '@tanstack/router-core',
            name: ['Redirect', 'NotFoundError'],
          },
        ],
      },
    ],
  },
};
