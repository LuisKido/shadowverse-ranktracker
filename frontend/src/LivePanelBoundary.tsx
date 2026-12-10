import { Component, type ReactNode } from "react";

type Props = {
  /** What the panel shows, for the notice: "el tablero", "tu Mazo". */
  name: string;
  /** Changes with each new piece of data (each poll): a failed panel tries again then. */
  resetKey: unknown;
  children: ReactNode;
};

type State = { failed: boolean };

/**
 * Keeps a live panel's failure in the panel. Without it, an error rendering the board,
 * say from data the front does not expect (a backend older than the front), unmounts
 * the whole app and leaves the screen blank in the middle of a match. With it, the panel
 * shows a notice and tries again with the next data, and the rest of the screen stays.
 */
export class LivePanelBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  componentDidUpdate(previous: Props) {
    if (this.state.failed && previous.resetKey !== this.props.resetKey) {
      this.setState({ failed: false });
    }
  }

  render() {
    if (this.state.failed) {
      return (
        <p role="alert" className="notice warning">
          No pude mostrar {this.props.name}. Lo reintento con los próximos datos.
        </p>
      );
    }
    return this.props.children;
  }
}
