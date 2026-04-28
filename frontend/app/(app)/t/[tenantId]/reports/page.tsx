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
import gsap from "gsap";

const COLORS = ["#0088FE", "#00C49F", "#FFBB28", "#FF8042", "#8884D8"];

export default function ReportsPage() {
  const params = useParams();
  const tenantId = params.tenantId as string;

  const [summary, setSummary] = useState<ReportSummary | null>(null);
  const [monthly, setMonthly] = useState<MonthlyBreakdown[]>([]);
  const [debts, setDebts] = useState<DebtEntry[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [debtPage, setDebtPage] = useState(1);
  const [debtTotal, setDebtTotal] = useState(1);
  const [debtPageSize, setDebtPageSize] = useState(5);

  const chartCardsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    async function loadData() {
      try {
        setIsLoading(true);
        const [summaryData, monthlyData, debtsData] = await Promise.all([
          reportApi.summary(tenantId),
          reportApi.monthly(tenantId),
          reportApi.debts(tenantId, debtPage, debtPageSize),
        ]);
        setSummary(summaryData);
        setMonthly(monthlyData);
        setDebts(debtsData.items);
        setDebtTotal(debtsData.pages);
      } catch (error) {
        console.error("Failed to load reports:", error);
        toast.error("Failed to load reports");
      } finally {
        setIsLoading(false);
      }
    }

    loadData();
  }, [tenantId, debtPage, debtPageSize]);

  useEffect(() => {
    if (!chartCardsRef.current || !summary) return;

    const tl = gsap.timeline({ defaults: { ease: "power3.out" } });

    tl.from(chartCardsRef.current?.children || [], {
      opacity: 0,
      y: 30,
      stagger: 0.15,
      duration: 0.5,
    });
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
      toast.success("Report exported successfully");
    } catch (error) {
      console.error("Failed to export report:", error);
      toast.error("Failed to export report");
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-muted-foreground">Loading reports...</p>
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
          <h1 className="text-3xl font-bold">Reports</h1>
          <p className="text-muted-foreground mt-1">
            View your group&apos;s financial summary and insights
          </p>
        </div>
        <Button onClick={handleExportCsv} variant="outline">
          <Download className="mr-2 h-4 w-4" />
          Export CSV
        </Button>
      </div>

      <Tabs defaultValue="summary" className="space-y-4">
        <TabsList>
          <TabsTrigger value="summary">Summary</TabsTrigger>
          <TabsTrigger value="monthly">Monthly</TabsTrigger>
          <TabsTrigger value="debts">Debts</TabsTrigger>
        </TabsList>

        <TabsContent value="summary" className="space-y-4">
          <div ref={chartCardsRef} className="grid gap-4 md:grid-cols-3">
            <Card>
              <CardHeader className="pb-3">
                <CardDescription>Total Payments</CardDescription>
                <CardTitle className="text-2xl">
                  {formatVnd(summary?.total_payments || 0)}
                </CardTitle>
              </CardHeader>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardDescription>Total Cash Outs</CardDescription>
                <CardTitle className="text-2xl">
                  {formatVnd(summary?.total_cash_outs || 0)}
                </CardTitle>
              </CardHeader>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardDescription>Total Transfers</CardDescription>
                <CardTitle className="text-2xl">
                  {formatVnd(summary?.total_transfers || 0)}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Category Breakdown</CardTitle>
              <CardDescription>Expenses by category</CardDescription>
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
                  <p>No category data available</p>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="monthly" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Monthly Breakdown</CardTitle>
              <CardDescription>
                Payment and cash out trends over time
              </CardDescription>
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
                        name="Payments"
                      />
                      <Bar
                        dataKey="total_cash_outs"
                        fill="#00C49F"
                        name="Cash Outs"
                      />
                      <Bar
                        dataKey="total_transfers"
                        fill="#FFBB28"
                        name="Transfers"
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="flex items-center justify-center h-64 text-muted-foreground">
                  <p>No monthly data available</p>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="debts" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Debt Overview</CardTitle>
              <CardDescription>Who owes whom within the group</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <DebtGraph debts={debts} />
                <PaginationControls
                  currentPage={debtPage}
                  totalPages={debtTotal}
                  onPageChange={setDebtPage}
                  pageSize={debtPageSize}
                  onPageSizeChange={setDebtPageSize}
                />
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
