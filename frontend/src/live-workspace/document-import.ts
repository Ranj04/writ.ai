export const DOCUMENT_TEMPLATE = `# Project name

## Approved decision
Describe the current company rule that governs this work.

## Ticket
Describe the engineering outcome being requested.

## Specification
Describe the requirements the implementation must satisfy.

## Tasks
- First engineering task
- Second engineering task

## Agent plan
- First action the coding agent will take
- Second action the coding agent will take

## Assigned coding agent
Coding Agent

## Approver role
engineering-admin
`;

const DOCUMENT_SUFFIXES = new Set([
  "md",
  "markdown",
  "txt",
  "pdf",
  "docx",
  "png",
  "jpg",
  "jpeg",
  "webp",
]);

const IMAGE_SUFFIXES = new Set(["png", "jpg", "jpeg", "webp"]);

function suffix(filename: string): string {
  return filename.split(".").pop()?.toLowerCase() ?? "";
}

export function isSupportedDocument(filename: string): boolean {
  return DOCUMENT_SUFFIXES.has(suffix(filename));
}

export function isImageDocument(filename: string): boolean {
  return IMAGE_SUFFIXES.has(suffix(filename));
}
