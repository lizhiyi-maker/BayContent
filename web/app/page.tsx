import { redirect } from "next/navigation";
import { DEMO_PRODUCT_ID } from "@/lib/demo";

/** 03 第 3 节：跳转到演示商品的工作台 */
export default function Home() {
  redirect(`/products/${DEMO_PRODUCT_ID}/workbench`);
}
