import type {ComponentProps} from 'react';

import {cn} from '@/lib/utils';

export function Card({className, ...props}: ComponentProps<'div'>) {
  return (
    <div
      {...props}
      data-slot="card"
      className={cn(
        'flex flex-col gap-4 rounded-xl border bg-card py-6',
        'text-card-foreground shadow-sm',
        className,
      )}
    />
  );
}

export function CardHeader({className, ...props}: ComponentProps<'div'>) {
  return (
    <div
      {...props}
      data-slot="card-header"
      className={cn('grid gap-2 px-6', className)}
    />
  );
}

export function CardTitle({className, ...props}: ComponentProps<'div'>) {
  return (
    <div
      {...props}
      data-slot="card-title"
      className={cn('font-semibold leading-tight', className)}
    />
  );
}

export function CardContent({className, ...props}: ComponentProps<'div'>) {
  return (
    <div
      {...props}
      data-slot="card-content"
      className={cn('px-6', className)}
    />
  );
}
