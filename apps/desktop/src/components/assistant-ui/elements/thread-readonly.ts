"use client";
import {createContext,useContext} from "react";
export const ThreadReadOnlyContext=createContext(false);
export const useThreadReadOnly=()=>useContext(ThreadReadOnlyContext);
