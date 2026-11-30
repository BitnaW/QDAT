// Short label shown in the file icon for an uploaded document.
export function fileTypeLabel(filename) {
  const extension = filename.split(".").pop().toLowerCase();
  return { pdf: "PDF", docx: "DOC", md: "MD" }[extension] ?? "TXT";
}
