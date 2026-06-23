import type React from 'react';
import { useUiLanguage } from '../../contexts/UiLanguageContext';
import { cn } from '../../utils/cn';
import { OctopusMark } from './OctopusMark';

type OctopusWordmarkProps = {
  collapsed?: boolean;
  variant?: 'default' | 'rail';
  className?: string;
};

/**
 * Lockup: octopus mark + 聪明的章鱼 / Smart Octopus name.
 * Collapses to the mark alone for the collapsed sidebar / rail.
 */
export const OctopusWordmark: React.FC<OctopusWordmarkProps> = ({
  collapsed = false,
  variant = 'default',
  className,
}) => {
  const { language } = useUiLanguage();
  const isRail = variant === 'rail';
  const primaryName = language === 'zh' ? '聪明的章鱼' : 'Smart Octopus';
  const subName = language === 'zh' ? 'SMART OCTOPUS' : '聪明的章鱼';

  return (
    <div className={cn('flex items-center', isRail ? 'gap-2' : 'gap-2.5', className)}>
      <div
        className={cn(
          'relative flex items-center justify-center bg-primary-gradient text-[hsl(var(--primary-foreground))] shadow-[0_12px_28px_var(--nav-brand-shadow)]',
          isRail ? 'h-9 w-9 rounded-[1rem]' : 'h-10 w-10 rounded-2xl',
        )}
      >
        <OctopusMark className={cn(isRail ? 'h-6 w-6' : 'h-7 w-7')} />
      </div>
      {!collapsed ? (
        <div className="min-w-0">
          <p
            className={cn(
              'truncate font-display font-semibold leading-tight text-foreground',
              isRail ? 'text-[0.95rem]' : 'text-[1.02rem]',
            )}
          >
            {primaryName}
          </p>
          <p className="truncate text-[0.6rem] font-medium uppercase tracking-[0.22em] text-secondary-text">
            {subName}
          </p>
        </div>
      ) : null}
    </div>
  );
};
