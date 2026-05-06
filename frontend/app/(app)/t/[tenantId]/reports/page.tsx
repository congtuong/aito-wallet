"use client";

import { useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { toast } from "sonner";
import { Download } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { reportApi, formatVnd } from "@/lib/api";
import { DebtGraph } from "@/components/DebtGraph";
import { PaginationControls } from "@/components/ui/pagination-controls";
import type { ReportSummary, MonthlyBreakdown, DebtEntry } from "@/lib/types";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import { useLocale } from "@/lib/locale-context";
import gsap from "gsap";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from "recharts";

const COLORS = ["#0088FE", "#00C49F", "#FFBB28", "#FF8042", "#8884D8"];

export default function ReportsPage() {
  const params = useParams();
  const tenantId = params.tenantId as string;
  const { t } = useLocale();

  // Static report data — fetch once on mount
  const [summary, setSummary] = useState<ReportSummary | null>(null);
  const [monthly, setMonthly] = useState<MonthlyBreakdown[]>([]);
  const [staticLoading, setStaticLoading] = useState(true);

  // Paginated debts — independent from static data
  const debts = usePaginatedData<DebtEntry>({
    fetcher: (page, pageSize) => reportApi.debts(tenantId, page, pageSize),
    deps: [tenantId],
  });

  useEffect(() => {
    let cancelled = false;
    async function loadStaticData() {
      try {
        const [summaryData, monthlyData] = await Promise.all([
          reportApi.summary(tenantId),
          reportApi.monthly(tenantId),
        ]);
        if (!cancelled) {
          setSummary(summaryData);
          setMonthly(monthlyData);
        }
      } catch (error) {
        console.error("Failed to load report data:", error);
        toast.error(t("reports.loadError"));
      } finally {
        if (!cancelled) setStaticLoading(false);
      }
    }
    loadStaticData();
    return () => {
      cancelled = true;
    };
  }, [tenantId, t]);

  // GSAP: chart cards animate once when summary data loads
  const chartCardsRef = useRef<HTMLDivElement>(null);
  const chartHasAnimated = useRef(false);

  useEffect(() => {
    if (!summary || chartHasAnimated.current || !chartCardsRef.current) return;
    chartHasAnimated.current = true;
    const ctx = gsap.context(() => {
      gsap.from(chartCardsRef.current!.children || [], {
        opacity: 0,
        y: 30,
        stagger: 0.15,
        duration: 0.5,
        ease: "power3.out",
      });
    }, chartCardsRef);
    return () => ctx.revert();
  }, [summary]);

  async function handleExportCsv() {
    try {
      const response = await reportApi.exportCsv(tenantId);
      const blob = new Blob([response.data], { type: response.content_type });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `report-${new Date().toISOString()}.csv`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      toast.success(t("reports.exportSuccess"));
    } catch (error) {
      console.error("Failed to export report:", error);
      toast.error(t("reports.exportError"));
    }
  }

  if (staticLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-muted-foreground">{t("reports.loading")}</p>
      </div>
    );
  }

  const categoryData =
    summary?.by_category.map((cat) => ({
      name: cat.category,
      value: cat.total_amount,
      count: cat.count,
    })) || [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">{t("reports.title")}</h1>
          <p className="text-muted-foreground mt-1">{t("reports.subtitle")}</p>
        </div>
        <Button onClick={handleExportCsv} variant="outline">
          <Download className="mr-2 h-4 w-4" />
          {t("reports.exportCsv")}
        </Button>
      </div>

      <Tabs defaultValue="summary" className="space-y-4">
        <TabsList>
          <TabsTrigger value="summary">{t("reports.tabs.summary")}</TabsTrigger>
          <TabsTrigger value="monthly">{t("reports.tabs.monthly")}</TabsTrigger>
          <TabsTrigger value="debts">{t("reports.tabs.debts")}</TabsTrigger>
        </TabsList>

        <TabsContent value="summary" className="space-y-4">
          <div ref={chartCardsRef} className="grid gap-4 md:grid-cols-3">
            <Card>
              <CardHeader className="pb-3">
                <CardDescription>
                  {t("reports.cards.totalPayments")}
                </CardDescription>
                <CardTitle className="text-2xl">
                  {formatVnd(summary?.total_payments || 0)}
                </CardTitle>
              </CardHeader>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardDescription>
                  {t("reports.cards.totalCashOuts")}
                </CardDescription>
                <CardTitle className="text-2xl">
                  {formatVnd(summary?.total_cash_outs || 0)}
                </CardTitle>
              </CardHeader>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardDescription>
                  {t("reports.cards.totalTransfers")}
                </CardDescription>
                <CardTitle className="text-2xl">
                  {formatVnd(summary?.total_transfers || 0)}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>{t("reports.category.title")}</CardTitle>
              <CardDescription>
                {t("reports.category.subtitle")}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {categoryData.length > 0 ? (
                <div className="h-80">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={categoryData}
                        cx="50%"
                        cy="50%"
                        labelLine={false}
                        label={({ name, value }) =>
                          `${name}: ${formatVnd(value)}`
                        }
                        outerRadius={80}
                        fill="#8884d8"
                        dataKey="value"
                      >
                        {categoryData.map((entry, index) => (
                          <Cell
                            key={`cell-${index}`}
                            fill={COLORS[index % COLORS.length]}
                          />
                        ))}
                      </Pie>
                      <Tooltip
                        formatter={(value) =>
                          value != null ? formatVnd(value as number) : ""
                        }
                      />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="flex items-center justify-center h-64 text-muted-foreground">
                  <p>{t("reports.category.empty")}</p>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="monthly" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>{t("reports.monthly.title")}</CardTitle>
              <CardDescription>{t("reports.monthly.subtitle")}</CardDescription>
            </CardHeader>
            <CardContent>
              {monthly.length > 0 ? (
                <div className="h-96">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={monthly}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="month" />
                      <YAxis />
                      <Tooltip
                        formatter={(value) =>
                          value != null ? formatVnd(value as number) : ""
                        }
                      />
                      <Bar
                        dataKey="total_payments"
                        fill="#0088FE"
                        name={t("reports.chart.payments")}
                      />
                      <Bar
                        dataKey="total_cash_outs"
                        fill="#00C49F"
                        name={t("reports.chart.cashOuts")}
                      />
                      <Bar
                        dataKey="total_transfers"
                        fill="#FFBB28"
                        name={t("reports.chart.transfers")}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="flex items-center justify-center h-64 text-muted-foreground">
                  <p>{t("reports.monthly.empty")}</p>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="debts" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>{t("reports.debts.title")}</CardTitle>
              <CardDescription>{t("reports.debts.subtitle")}</CardDescription>
            </CardHeader>
            <CardContent>
              <div key={debts.page} className="space-y-4 animate-page-in">
                {debts.loading && debts.items.length === 0 ? (
                  <div className="flex items-center justify-center py-8">
                    <p className="text-muted-foreground">
                      {t("reports.debts.loading")}
                    </p>
                  </div>
                ) : (
                  <DebtGraph debts={debts.items} />
                )}
              </div>
              <PaginationControls
                currentPage={debts.page}
                totalPages={debts.totalPages}
                onPageChange={debts.setPage}
                pageSize={debts.pageSize}
                onPageSizeChange={debts.setPageSize}
              />
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
