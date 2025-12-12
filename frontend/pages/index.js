import React, { useState, useCallback, useEffect } from 'react';
import Head from 'next/head';
import axios from 'axios';
import { Upload, FileType, ArrowRight, Download, Loader2, CheckCircle, FileText, RefreshCw, AlertCircle, Clock, XCircle, Layers } from 'lucide-react';

export default function Home() {
  const [files, setFiles] = useState([]);
  const [targetFormat, setTargetFormat] = useState('pdf');
  const [status, setStatus] = useState('idle'); // idle, converting, success, error
  const [errorMessage, setErrorMessage] = useState('');
  const [isDragging, setIsDragging] = useState(false);
  const [jobs, setJobs] = useState([]);

  const formats = [
    { value: 'pdf', label: 'PDF Document (.pdf)', icon: '📄' },
    { value: 'docx', label: 'Word Document (.docx)', icon: '📝' },
    { value: 'md', label: 'Markdown (.md)', icon: '⬇️' },
    { value: 'html', label: 'HTML (.html)', icon: '🌐' },
    { value: 'txt', label: 'Plain Text (.txt)', icon: '📃' },
    { value: 'csv', label: 'CSV (.csv)', icon: '📊' },
    { value: 'xlsx', label: 'Excel (.xlsx)', icon: '📈' },
    { value: 'epub', label: 'EPUB Ebook (.epub)', icon: '📚' },
  ];

  // Load jobs from localStorage on mount
  useEffect(() => {
    const savedJobs = localStorage.getItem('textflux_jobs');
    if (savedJobs) {
      setJobs(JSON.parse(savedJobs));
    }
  }, []);

  // Save jobs to localStorage whenever they change
  useEffect(() => {
    localStorage.setItem('textflux_jobs', JSON.stringify(jobs));
  }, [jobs]);

  // Poll for job status
  useEffect(() => {
    const interval = setInterval(async () => {
      const activeJobs = jobs.filter(job => job.status === 'queued' || job.status === 'processing');
      
      if (activeJobs.length === 0) return;

      const updatedJobs = await Promise.all(jobs.map(async (job) => {
        if (job.status === 'queued' || job.status === 'processing') {
          try {
            const response = await axios.get(`http://localhost:8000/jobs/${job.id}`);
            return { ...job, ...response.data };
          } catch (error) {
            console.error(`Failed to poll job ${job.id}`, error);
            return job;
          }
        }
        return job;
      }));

      // Only update state if something changed to avoid re-renders
      if (JSON.stringify(updatedJobs) !== JSON.stringify(jobs)) {
        setJobs(updatedJobs);
      }
    }, 2000); // Poll every 2 seconds

    return () => clearInterval(interval);
  }, [jobs]);

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      setFiles(Array.from(e.target.files));
      setStatus('idle');
      setErrorMessage('');
    }
  };

  const handleDragOver = useCallback((e) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e) => {
    e.preventDefault();
    setIsDragging(false);
  }, []);

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      setFiles(Array.from(e.dataTransfer.files));
      setStatus('idle');
      setErrorMessage('');
    }
  }, []);

  const handleConvert = async () => {
    if (files.length === 0) return;

    setStatus('converting');
    setErrorMessage('');

    const uploadPromises = files.map(async (file) => {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('target_format', targetFormat);

      try {
        const response = await axios.post('http://localhost:8000/convert', formData);
        const jobId = response.data.job_id;

        return {
          id: jobId,
          filename: file.name,
          target_format: targetFormat,
          status: 'queued',
          created_at: new Date().toISOString()
        };
      } catch (error) {
        console.error(`Failed to convert ${file.name}`, error);
        return {
          id: `failed-${Date.now()}-${Math.random()}`,
          filename: file.name,
          target_format: targetFormat,
          status: 'failed',
          created_at: new Date().toISOString()
        };
      }
    });

    try {
      const newJobs = await Promise.all(uploadPromises);
      setJobs(prev => [...newJobs, ...prev]);
      setStatus('idle');
      setFiles([]); // Clear selection
    } catch (error) {
      console.error("Batch conversion failed", error);
      setStatus('error');
      setErrorMessage('Some files failed to start conversion.');
    }
  };

  const handleDownload = async (job) => {
    try {
      const response = await axios.get(`http://localhost:8000/jobs/${job.id}/download`, {
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `${job.filename.split('.')[0]}.${job.target_format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (error) {
      console.error("Download failed", error);
      alert("Download failed. The file might have expired.");
    }
  };

  const clearJobs = () => {
    setJobs([]);
    localStorage.removeItem('textflux_jobs');
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-indigo-100 via-purple-50 to-pink-100 flex flex-col items-center justify-center py-12 px-4 sm:px-6 lg:px-8 font-sans text-slate-800">
      <Head>
        <title>TextFlux - Universal Text Converter</title>
        <meta name="description" content="Convert text files instantly" />
      </Head>

      <div className="w-full max-w-6xl grid grid-cols-1 lg:grid-cols-2 gap-12 items-start">
        
        {/* Left Side: Branding & Info */}
        <div className="text-left space-y-8 lg:sticky lg:top-12">
          <div className="space-y-6">
            <div className="inline-flex items-center space-x-2 bg-white/60 backdrop-blur-sm px-4 py-2 rounded-full border border-white/50 shadow-sm">
              <span className="flex h-2 w-2 rounded-full bg-green-500 animate-pulse"></span>
              <span className="text-sm font-medium text-slate-600">Online & Ready</span>
            </div>
            
            <h1 className="text-5xl md:text-7xl font-black tracking-tight text-transparent bg-clip-text bg-gradient-to-r from-indigo-600 to-purple-600">
              TextFlux
            </h1>
            <p className="text-lg md:text-xl text-slate-600 leading-relaxed max-w-lg">
              The ultimate tool for converting your documents. 
              Support for <span className="font-semibold text-indigo-600">Markdown, HTML, CSV, PDF, EPUB</span> and more.
            </p>
            
            <div className="flex flex-wrap gap-3">
              {['Fast', 'Secure', 'Free', 'Batch Processing'].map((tag) => (
                <span key={tag} className="px-3 py-1 bg-white/50 border border-indigo-100 rounded-md text-xs font-semibold text-indigo-600 uppercase tracking-wider">
                  {tag}
                </span>
              ))}
            </div>
          </div>

          {/* Recent Jobs List (Desktop) */}
          <div className="hidden lg:block bg-white/60 backdrop-blur-md rounded-2xl border border-white/50 shadow-lg overflow-hidden">
            <div className="p-6 border-b border-slate-100 flex justify-between items-center">
              <h3 className="font-bold text-slate-700 flex items-center gap-2">
                <Clock className="w-5 h-5 text-indigo-500" />
                Recent Conversions
              </h3>
              {jobs.length > 0 && (
                <button onClick={clearJobs} className="text-xs text-slate-400 hover:text-red-500 transition-colors">
                  Clear History
                </button>
              )}
            </div>
            <div className="max-h-[400px] overflow-y-auto p-4 space-y-3">
              {jobs.length === 0 ? (
                <div className="text-center py-8 text-slate-400 text-sm">
                  No recent conversions
                </div>
              ) : (
                jobs.map((job) => (
                  <div key={job.id} className="bg-white p-4 rounded-xl shadow-sm border border-slate-100 flex items-center justify-between group hover:shadow-md transition-all">
                    <div className="flex items-center gap-3 overflow-hidden">
                      <div className={`p-2 rounded-lg ${
                        job.status === 'completed' ? 'bg-green-50 text-green-600' :
                        job.status === 'failed' ? 'bg-red-50 text-red-600' :
                        'bg-indigo-50 text-indigo-600'
                      }`}>
                        {job.status === 'completed' ? <CheckCircle className="w-5 h-5" /> :
                         job.status === 'failed' ? <XCircle className="w-5 h-5" /> :
                         <Loader2 className="w-5 h-5 animate-spin" />}
                      </div>
                      <div className="min-w-0">
                        <p className="font-medium text-slate-800 truncate text-sm">{job.filename}</p>
                        <p className="text-xs text-slate-500 flex items-center gap-1">
                          To: <span className="uppercase font-bold">{job.target_format}</span>
                          <span className="w-1 h-1 rounded-full bg-slate-300 mx-1"></span>
                          <span className="capitalize">{job.status}</span>
                        </p>
                      </div>
                    </div>
                    {job.status === 'completed' && (
                      <button 
                        onClick={() => handleDownload(job)}
                        className="p-2 text-indigo-600 hover:bg-indigo-50 rounded-lg transition-colors"
                        title="Download"
                      >
                        <Download className="w-5 h-5" />
                      </button>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Right Side: Converter Card */}
        <div className="space-y-8">
          <div className="w-full bg-white/80 backdrop-blur-xl rounded-3xl shadow-2xl border border-white/50 overflow-hidden transition-all duration-300 hover:shadow-indigo-200/50">
            <div className="p-8 space-y-8">
              
              {/* Header inside card */}
              <div className="flex items-center justify-between">
                <h2 className="text-xl font-bold text-slate-800 flex items-center gap-2">
                  <RefreshCw className={`w-5 h-5 text-indigo-500 ${status === 'converting' ? 'animate-spin' : ''}`} />
                  New Conversion
                </h2>
              </div>

              {/* Main Content Area */}
              <div className="space-y-6">
                
                {/* Dropzone */}
                {files.length === 0 ? (
                  <div 
                    onDragOver={handleDragOver}
                    onDragLeave={handleDragLeave}
                    onDrop={handleDrop}
                    className={`relative group border-2 border-dashed rounded-2xl p-8 transition-all duration-200 ease-in-out text-center cursor-pointer
                      ${isDragging 
                        ? 'border-indigo-500 bg-indigo-50/50 scale-[1.02]' 
                        : 'border-slate-200 hover:border-indigo-400 hover:bg-slate-50/50'
                      }`}
                  >
                    <input 
                      type="file" 
                      multiple
                      className="absolute inset-0 w-full h-full opacity-0 cursor-pointer" 
                      onChange={handleFileChange} 
                    />
                    <div className="flex flex-col items-center justify-center space-y-4 pointer-events-none">
                      <div className={`p-4 rounded-full bg-indigo-50 text-indigo-500 transition-transform duration-300 group-hover:scale-110 group-hover:rotate-3`}>
                        <Upload className="w-8 h-8" />
                      </div>
                      <div>
                        <p className="text-base font-semibold text-slate-700">
                          Drop your files here
                        </p>
                        <p className="text-sm text-slate-400 mt-1">
                          or click to browse (Multiple allowed)
                        </p>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="bg-indigo-50/50 border border-indigo-100 rounded-2xl p-6 animate-in fade-in slide-in-from-bottom-4 duration-300">
                    <div className="flex items-center justify-between mb-4">
                      <div className="flex items-center space-x-2 text-indigo-700 font-semibold">
                        <Layers className="w-5 h-5" />
                        <span>{files.length} Files Selected</span>
                      </div>
                      {status !== 'converting' && (
                        <button 
                          onClick={() => setFiles([])}
                          className="text-xs text-slate-500 hover:text-red-500 underline"
                        >
                          Clear All
                        </button>
                      )}
                    </div>
                    <div className="max-h-[150px] overflow-y-auto space-y-2 pr-2 custom-scrollbar">
                      {files.map((f, idx) => (
                        <div key={idx} className="flex items-center justify-between bg-white/60 p-2 rounded-lg text-sm">
                          <span className="truncate max-w-[200px] text-slate-700">{f.name}</span>
                          <span className="text-xs text-slate-400">{(f.size / 1024).toFixed(1)} KB</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Controls */}
                <div className={`space-y-6 transition-all duration-300 ${files.length === 0 ? 'opacity-50 pointer-events-none blur-[1px]' : 'opacity-100'}`}>
                  
                  <div className="space-y-2">
                    <label className="text-xs font-bold text-slate-400 uppercase tracking-wider">Convert all to</label>
                    <div className="grid grid-cols-2 gap-3">
                      <select
                        value={targetFormat}
                        onChange={(e) => setTargetFormat(e.target.value)}
                        className="col-span-2 block w-full pl-4 pr-10 py-3 text-base border-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent sm:text-sm rounded-xl bg-slate-50 hover:bg-white transition-colors cursor-pointer appearance-none"
                        style={{ backgroundImage: `url("data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 20 20'%3e%3cpath stroke='%236b7280' stroke-linecap='round' stroke-linejoin='round' stroke-width='1.5' d='M6 8l4 4 4-4'/%3e%3c/svg%3e")`, backgroundPosition: `right 0.5rem center`, backgroundRepeat: `no-repeat`, backgroundSize: `1.5em 1.5em` }}
                      >
                        {formats.map((f) => (
                          <option key={f.value} value={f.value}>
                            {f.icon} {f.label}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  {/* Action Button */}
                  <div>
                    <button
                      onClick={handleConvert}
                      disabled={files.length === 0 || status === 'converting'}
                      className={`group relative w-full flex items-center justify-center py-4 px-4 border border-transparent text-base font-bold rounded-xl text-white shadow-lg transition-all duration-200
                        ${files.length === 0 || status === 'converting' 
                          ? 'bg-slate-300 cursor-not-allowed shadow-none' 
                          : 'bg-indigo-600 hover:bg-indigo-700 hover:shadow-indigo-200 hover:-translate-y-0.5'
                        }`}
                    >
                      {status === 'converting' ? (
                        <>
                          <Loader2 className="animate-spin -ml-1 mr-3 h-5 w-5" />
                          Processing Batch...
                        </>
                      ) : (
                        <>
                          Convert {files.length > 0 ? `${files.length} Files` : 'Now'}
                          <ArrowRight className="ml-2 h-5 w-5 group-hover:translate-x-1 transition-transform" />
                        </>
                      )}
                    </button>
                  </div>
                </div>

                {/* Error Message */}
                {status === 'error' && (
                  <div className="rounded-xl bg-red-50 p-4 border border-red-100 animate-in fade-in slide-in-from-top-2">
                    <div className="flex">
                      <AlertCircle className="h-5 w-5 text-red-400" />
                      <div className="ml-3">
                        <h3 className="text-sm font-medium text-red-800">Error</h3>
                        <div className="mt-1 text-sm text-red-700">
                          {errorMessage}
                        </div>
                      </div>
                    </div>
                  </div>
                )}

              </div>
            </div>
          </div>

          {/* Recent Jobs List (Mobile) */}
          <div className="lg:hidden bg-white/60 backdrop-blur-md rounded-2xl border border-white/50 shadow-lg overflow-hidden">
            <div className="p-6 border-b border-slate-100 flex justify-between items-center">
              <h3 className="font-bold text-slate-700 flex items-center gap-2">
                <Clock className="w-5 h-5 text-indigo-500" />
                Recent Conversions
              </h3>
              {jobs.length > 0 && (
                <button onClick={clearJobs} className="text-xs text-slate-400 hover:text-red-500 transition-colors">
                  Clear
                </button>
              )}
            </div>
            <div className="max-h-[400px] overflow-y-auto p-4 space-y-3">
              {jobs.length === 0 ? (
                <div className="text-center py-8 text-slate-400 text-sm">
                  No recent conversions
                </div>
              ) : (
                jobs.map((job) => (
                  <div key={job.id} className="bg-white p-4 rounded-xl shadow-sm border border-slate-100 flex items-center justify-between">
                    <div className="flex items-center gap-3 overflow-hidden">
                      <div className={`p-2 rounded-lg ${
                        job.status === 'completed' ? 'bg-green-50 text-green-600' :
                        job.status === 'failed' ? 'bg-red-50 text-red-600' :
                        'bg-indigo-50 text-indigo-600'
                      }`}>
                        {job.status === 'completed' ? <CheckCircle className="w-5 h-5" /> :
                         job.status === 'failed' ? <XCircle className="w-5 h-5" /> :
                         <Loader2 className="w-5 h-5 animate-spin" />}
                      </div>
                      <div className="min-w-0">
                        <p className="font-medium text-slate-800 truncate text-sm">{job.filename}</p>
                        <p className="text-xs text-slate-500 flex items-center gap-1">
                          To: <span className="uppercase font-bold">{job.target_format}</span>
                        </p>
                      </div>
                    </div>
                    {job.status === 'completed' && (
                      <button 
                        onClick={() => handleDownload(job)}
                        className="p-2 text-indigo-600 hover:bg-indigo-50 rounded-lg transition-colors"
                      >
                        <Download className="w-5 h-5" />
                      </button>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
      
      {/* Footer */}
      <div className="mt-12 text-center text-slate-400 text-sm">
        <p>© {new Date().getFullYear()} TextFlux. All rights reserved.</p>
      </div>
    </div>
  );
}
