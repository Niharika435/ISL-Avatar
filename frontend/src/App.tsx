import AvatarViewport from "./components/AvatarViewport";
import { APP_NAME } from "./config";

export default function App() {
  return (
    <main>
      <h1>{APP_NAME}</h1>
      <AvatarViewport />
    </main>
  );
}