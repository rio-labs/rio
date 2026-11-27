import { ComponentStatesUpdateContext } from "../componentManagement";
import { applyIcon } from "../designApplication";
import { ComponentBase, ComponentState, DeltaState } from "./componentBase";

export type PdfViewerState = ComponentState & {
    _type_: "PdfViewer-builtin";
    pdfUrl: string | null;
};

export class PdfViewerComponent extends ComponentBase<PdfViewerState> {
    private objectElement: HTMLObjectElement;
    private fallbackColumn: HTMLElement;
    private downloadLink: HTMLAnchorElement;

    createElement(context: ComponentStatesUpdateContext): HTMLElement {
        let element = document.createElement("div");
        element.classList.add("rio-pdf-viewer");

        // Create an object element for PDF viewing
        this.objectElement = document.createElement("object");
        this.objectElement.type = "application/pdf";
        this.objectElement.setAttribute("aria-label", "PDF document");
        element.appendChild(this.objectElement);

        // Add fallback content, should the object element fail to load
        this.fallbackColumn = document.createElement("div");
        this.fallbackColumn.classList.add("rio-pdf-viewer-fallback");
        this.objectElement.appendChild(this.fallbackColumn);

        let iconElement = document.createElement("div");
        this.fallbackColumn.appendChild(iconElement);
        applyIcon(iconElement, "material/error", "danger");

        // Explain the problem and offer a download instead
        let textElement = document.createElement("div");
        this.fallbackColumn.appendChild(textElement);

        this.downloadLink = document.createElement("a");
        this.downloadLink.textContent = "download";
        this.downloadLink.download = "";
        this.downloadLink.target = "_blank";

        textElement.append(
            "The PDF document cannot be displayed in your browser.",
            document.createElement("br"),
            "You can try to ",
            this.downloadLink,
            " it instead."
        );

        return element;
    }

    updateElement(
        deltaState: DeltaState<PdfViewerState>,
        context: ComponentStatesUpdateContext
    ): void {
        super.updateElement(deltaState, context);

        // Without a document, show nothing and offer nothing to download
        if (deltaState.pdfUrl === null) {
            this.objectElement.removeAttribute("data");
            this.downloadLink.removeAttribute("href");
        } else if (
            deltaState.pdfUrl !== undefined &&
            this.objectElement.data !== deltaState.pdfUrl
        ) {
            // Update the PDF source, and the download link along with it
            this.objectElement.data = deltaState.pdfUrl;
            this.downloadLink.href = deltaState.pdfUrl;
        }
    }
}
