"use client";

import * as React from "react";
import { PencilIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field, FieldError, FieldLabel } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";

export interface InlineEditProps {
  value: string;
  label: string;
  isEditing: boolean;
  onEditingChange: (editing: boolean) => void;
  /** Submit intent only. Keep isEditing true until the authoritative owner confirms success. */
  onSubmit: (value: string) => void;
  onCancel?: () => void;
  disabled?: boolean;
  readOnly?: boolean;
  pending?: boolean;
  error?: React.ReactNode;
  renderValue?: (value: string) => React.ReactNode;
}

function InlineEditForm({
  value,
  label,
  onSubmit,
  onCancel,
  pending,
  error,
  disabled,
}: {
  value: string;
  label: string;
  onSubmit: (value: string) => void;
  onCancel: () => void;
  pending: boolean;
  error?: React.ReactNode;
  disabled: boolean;
}) {
  const [draft, setDraft] = React.useState(value);
  const id = React.useId();
  const inputRef = React.useRef<HTMLInputElement>(null);
  React.useEffect(() => {
    inputRef.current?.focus();
  }, []);
  return (
    <form
      data-slot="inline-edit-form"
      aria-busy={pending}
      className="flex min-w-0 flex-col gap-[var(--ds-space-100)]"
      onSubmit={(event) => {
        event.preventDefault();
        if (!pending && !disabled) onSubmit(draft);
      }}
      onKeyDown={(event) => {
        if (
          event.key === "Escape" &&
          !event.nativeEvent.isComposing &&
          !pending &&
          !disabled
        ) {
          event.preventDefault();
          event.stopPropagation();
          onCancel();
        }
      }}
    >
      <Field data-invalid={Boolean(error)}>
        <FieldLabel htmlFor={id}>{label}</FieldLabel>
        <Input
          ref={inputRef}
          id={id}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          disabled={pending || disabled}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : undefined}
        />
        {error && <FieldError id={`${id}-error`}>{error}</FieldError>}
      </Field>
      <div className="flex flex-wrap gap-[var(--ds-space-100)]">
        <Button type="submit" size="sm" disabled={pending || disabled}>
          {pending && (
            <Spinner
              aria-hidden="true"
              role="presentation"
              data-icon="inline-start"
            />
          )}
          确认
        </Button>
        <Button
          type="button"
          variant="subtle"
          size="sm"
          disabled={pending || disabled}
          onClick={onCancel}
        >
          取消
        </Button>
      </div>
    </form>
  );
}

export function InlineEdit({
  value,
  label,
  isEditing,
  onEditingChange,
  onSubmit,
  onCancel,
  disabled = false,
  readOnly = false,
  pending = false,
  error,
  renderValue,
}: InlineEditProps) {
  const editButton = React.useRef<HTMLButtonElement>(null);
  const previousEditing = React.useRef(isEditing);
  React.useEffect(() => {
    if (previousEditing.current && !isEditing) editButton.current?.focus();
    previousEditing.current = isEditing;
  }, [isEditing]);
  if (isEditing && !readOnly)
    return (
      <InlineEditForm
        value={value}
        label={label}
        onSubmit={onSubmit}
        pending={pending}
        error={error}
        disabled={disabled}
        onCancel={() => {
          onCancel?.();
          onEditingChange(false);
        }}
      />
    );
  return (
    <div
      data-slot="inline-edit"
      className="flex min-w-0 flex-col gap-[var(--ds-space-100)] text-[var(--ds-text)] [font:var(--ds-font-body)]"
    >
      <span className="font-[number:var(--ds-font-weight-medium)]">
        {label}
      </span>
      <div className="flex min-w-0 items-start gap-[var(--ds-space-100)]">
        <span className="min-w-0 break-words">
          {renderValue ? renderValue(value) : value || "未填写"}
        </span>
        {!readOnly && (
          <Button
            ref={editButton}
            type="button"
            variant="subtle"
            size="icon-sm"
            aria-label={`编辑 ${label}`}
            disabled={disabled || pending}
            onClick={() => onEditingChange(true)}
          >
            <PencilIcon aria-hidden="true" />
          </Button>
        )}
      </div>
    </div>
  );
}
