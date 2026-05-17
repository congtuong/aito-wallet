import { describe, expect, test } from 'bun:test'
import { render, screen } from '@testing-library/react'
import { BaseToolRenderer } from '../BaseToolRenderer'

describe('BaseToolRenderer', () => {
  const args = { expense_name: 'Court A', amount: 500000 }
  const result = { success: true, id: 'exp-123' }

  test('shows Parameters and Result when showDebugInfo is true', () => {
    render(
      <BaseToolRenderer
        status="complete"
        name="create_expense"
        args={args}
        result={result}
        showDebugInfo={true}
      />
    )

    expect(screen.getByText('Parameters')).toBeDefined()
    expect(screen.getByText('Result')).toBeDefined()
    expect(screen.getByText(/"expense_name"/)).toBeDefined()
    expect(screen.getByText(/"exp-123"/)).toBeDefined()
  })

  test('hides Parameters and Result when showDebugInfo is false', () => {
    render(
      <BaseToolRenderer
        status="complete"
        name="create_expense"
        args={args}
        result={result}
        showDebugInfo={false}
      />
    )

    expect(screen.queryByText('Parameters')).toBeNull()
    expect(screen.queryByText('Result')).toBeNull()
    // Title/status should still render
    expect(screen.getByText(/create_expense/)).toBeDefined()
  })

  test('shows status icon regardless of showDebugInfo', () => {
    const { rerender } = render(
      <BaseToolRenderer status="complete" name="test_tool" showDebugInfo={false} />
    )
    expect(screen.getByText(/test_tool/)).toBeDefined()

    rerender(
      <BaseToolRenderer status="error" name="test_tool" showDebugInfo={false} />
    )
    expect(screen.getByText(/test_tool/)).toBeDefined()
  })

  test('renders custom children when provided, ignoring showDebugInfo', () => {
    render(
      <BaseToolRenderer status="complete" name="test_tool" showDebugInfo={false}>
        <div data-testid="custom-child">Custom content</div>
      </BaseToolRenderer>
    )

    expect(screen.getByTestId('custom-child')).toBeDefined()
    expect(screen.getByText('Custom content')).toBeDefined()
  })

  test('hides raw JSON when showDebugInfo is false even without children', () => {
    render(
      <BaseToolRenderer
        status="inProgress"
        name="search"
        args={{ query: 'test' }}
        result="Found 3 items"
        showDebugInfo={false}
      />
    )

    expect(screen.queryByText('Parameters')).toBeNull()
    expect(screen.queryByText('Result')).toBeNull()
    expect(screen.queryByText(/"query"/)).toBeNull()
    expect(screen.queryByText('Found 3 items')).toBeNull()
  })
})
