'use client';

import { useRef, useEffect, useMemo } from 'react';
import gsap from 'gsap';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { DollarSign, TrendingDown, TrendingUp } from 'lucide-react';
import { formatVnd } from '@/lib/api';
import { useLocale } from '@/lib/locale-context';
import type { MemberResponse, ReportSummary } from '@/lib/types';

interface PortfolioSummaryCardsProps {
  members: MemberResponse[];
  reportSummary: ReportSummary | null;
}

export function PortfolioSummaryCards({ members }: PortfolioSummaryCardsProps) {
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);

  const { totalDebt, totalReceivable, netPosition, debtorCount, creditorCount } = useMemo(() => {
    let debt = 0;
    let receivable = 0;
    let debtors = 0;
    let creditors = 0;

    for (const m of members) {
      if (m.remaining_debt > 0) {
        debt += m.remaining_debt;
        debtors++;
      }
      if (m.credit > 0) {
        receivable += m.credit;
        creditors++;
      }
    }

    const net = receivable - debt;
    return { totalDebt: debt, totalReceivable: receivable, netPosition: net, debtorCount: debtors, creditorCount: creditors };
  }, [members]);

  useEffect(() => {
    if (!containerRef.current) return;
    const cards = containerRef.current.querySelectorAll<HTMLElement>('[data-portfolio-card]');
    if (cards.length === 0) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        cards,
        { y: 40, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.8, stagger: 0.1, ease: 'power3.out', delay: 0.4 },
      );
    }, containerRef);
    return () => ctx.revert();
  }, []);

  return (
    <div ref={containerRef} className="flex md:grid gap-6 md:grid-cols-3 overflow-x-auto pb-4 md:pb-0 scrollbar-none -mx-4 px-4 md:mx-0 md:px-0">
      {/* Total Debt */}
      <Card data-portfolio-card className="border-primary/5 bg-card rounded-[2rem] md:rounded-[2.5rem] shadow-sm relative overflow-hidden group shrink-0 w-[280px] md:w-auto">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-bold uppercase tracking-[0.2em] text-muted-foreground flex items-center gap-2">
            <TrendingDown className="h-4 w-4 text-amber-500" />
            {t('dashboard.portfolio.totalDebt')}
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-4xl font-black tracking-tighter text-amber-600 group-hover:text-amber-500 transition-colors">
            {formatVnd(totalDebt)}
          </div>
          <p className="text-xs mt-2 text-muted-foreground font-medium">
            {t('dashboard.portfolio.debtors', { count: debtorCount })}
          </p>
        </CardContent>
      </Card>

      {/* Total Receivable */}
      <Card data-portfolio-card className="border-primary/5 bg-card rounded-[2rem] md:rounded-[2.5rem] shadow-sm relative overflow-hidden group shrink-0 w-[280px] md:w-auto">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-bold uppercase tracking-[0.2em] text-muted-foreground flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-emerald-500" />
            {t('dashboard.portfolio.totalReceivable')}
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-4xl font-black tracking-tighter text-emerald-600 group-hover:text-emerald-500 transition-colors">
            {formatVnd(totalReceivable)}
          </div>
          <p className="text-xs mt-2 text-muted-foreground font-medium">
            {t('dashboard.portfolio.creditors', { count: creditorCount })}
          </p>
        </CardContent>
      </Card>

      {/* Net Position */}
      <Card data-portfolio-card className="border-primary/5 bg-gradient-to-br from-primary to-indigo-600 text-white rounded-[2rem] md:rounded-[2.5rem] shadow-2xl relative overflow-hidden shrink-0 w-[280px] md:w-auto">
        <div className="absolute top-0 right-0 p-8 opacity-10">
          <DollarSign className="h-24 w-24" />
        </div>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-bold uppercase tracking-[0.2em] opacity-80 text-white">
            {t('dashboard.portfolio.netPosition')}
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-4xl font-black tracking-tighter">
            {formatVnd(netPosition)}
          </div>
          <p className="text-xs mt-2 opacity-60 font-medium">
            {t('dashboard.stats.totalFund')}
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
