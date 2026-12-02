package com.equifolio.forecast;

import java.time.LocalDate;
import java.util.*;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

/** Exact counterpart of the versioned 32-feature Python pipeline. Never fills missing prices. */
public final class UniversalStockFeatures {
 public static final List<String> NAMES=List.of("ret5","ret20","ret60","vol20","drawdown60","market20","relative20","ma20","ret1","ret10","ret120","ret250","ma60","ma200","vol5","vol60","vol_ratio","rsi14","drawdown20","market60","market120","marketvol20","relative60","relative120","vn30ret20","vn30ret60","vn30vol20","relative_vn30","has120","has250","has200","vn30_available");
 public record Bar(LocalDate date,double close,double volume){}
 public record Input(float[] features,LocalDate asOf,int historySessions){}
 private UniversalStockFeatures(){}
 public static Input build(List<Bar> stock,List<Bar> market,List<Bar> vn30,LocalDate cutoff,LocalDate today){
  var cal=market.stream().filter(b->!b.date().isAfter(cutoff)).sorted(Comparator.comparing(Bar::date)).toList();
  int n=cal.size();if(n<61||cal.getLast().date().isBefore(today.minusDays(7)))throw insufficient();
  var s=masked(stock);var m=masked(market);var v=masked(vn30);
  double[] c=new double[n],ix=new double[n],vx=new double[n];
  for(int i=0;i<n;i++){LocalDate day=cal.get(i).date();c[i]=s.getOrDefault(day,Double.NaN);ix[i]=m.getOrDefault(day,Double.NaN);vx[i]=v.getOrDefault(day,Double.NaN);}
  int end=n-1;if(!ready(c,61)||!ready(ix,61))throw insufficient();
  boolean h120=ready(c,121),h250=ready(c,251),h200=ready(c,200),mh120=ready(ix,121),vr=ready(vx,61);
  double ret5=ret(c,5),ret20=ret(c,20),ret60=ret(c,60),market20=ret(ix,20),market60=ret(ix,60);
  double vol5=vol(c,5),vol60=vol(c,60),ret120=h120?ret(c,120):0,market120=mh120?ret(ix,120):0;
  double gain=0,loss=0;for(int i=n-14;i<n;i++){double r=c[i]/c[i-1]-1;gain+=Math.max(0,r)/14;loss+=Math.max(0,-r)/14;}
  double vr20=vr?ret(vx,20):0;
  double[] f={ret5,ret20,ret60,vol(c,20),drawdown(c,60),market20,ret20-market20,ma(c,20),ret(c,1),ret(c,10),ret120,h250?ret(c,250):0,ma(c,60),h200?ma(c,200):0,vol5,vol60,vol5/Math.max(vol60,1e-5),gain/Math.max(gain+loss,1e-10),drawdown(c,20),market60,market120,vol(ix,20),ret60-market60,h120&&mh120?ret120-market120:0,vr20,vr?ret(vx,60):0,vr?vol(vx,20):0,vr?ret20-vr20:0,h120?1:0,h250?1:0,h200?1:0,vr?1:0};
  float[] features=new float[32];for(int i=0;i<32;i++){features[i]=(float)f[i];if(!Float.isFinite(features[i]))throw insufficient();}
  int history=0;for(int i=end;i>=0&&Double.isFinite(c[i]);i--)history++;
  return new Input(features,cal.getLast().date(),history);
 }
 private static Map<LocalDate,Double> masked(List<Bar> bars){
  var sorted=bars.stream().sorted(Comparator.comparing(Bar::date)).toList();Map<LocalDate,Double> result=new HashMap<>();double previous=Double.NaN;
  for(var b:sorted){boolean ok=Double.isFinite(b.close())&&b.close()>0&&Double.isFinite(b.volume())&&b.volume()>0;
   if(Double.isFinite(previous)&&Math.abs(b.close()/previous-1)>.2)ok=false;
   result.put(b.date(),ok?b.close():Double.NaN);previous=b.close();}
  return result;
 }
 private static boolean ready(double[] a,int size){if(a.length<size)return false;for(int i=a.length-size;i<a.length;i++)if(!Double.isFinite(a[i]))return false;return true;}
 private static double ret(double[] a,int lag){return a[a.length-1]/a[a.length-1-lag]-1;}
 private static double ma(double[] a,int w){double sum=0;for(int i=a.length-w;i<a.length;i++)sum+=a[i];return a[a.length-1]/(sum/w)-1;}
 private static double drawdown(double[] a,int w){double max=0;for(int i=a.length-w;i<a.length;i++)max=Math.max(max,a[i]);return a[a.length-1]/max-1;}
 private static double vol(double[] a,int w){double mean=0;for(int i=a.length-w;i<a.length;i++)mean+=(a[i]/a[i-1]-1)/w;double ss=0;for(int i=a.length-w;i<a.length;i++)ss+=Math.pow(a[i]/a[i-1]-1-mean,2);return Math.sqrt(ss/(w-1));}
 private static ResponseStatusException insufficient(){return new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,"Chưa đủ 61 phiên liên tiếp hợp lệ, dữ liệu đã cũ hoặc có biến động cần kiểm tra. Chưa thể dự báo mã này.");}
}
